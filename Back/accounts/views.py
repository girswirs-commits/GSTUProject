"""
Представления (views) для аккаунтов пользователей.
Здесь живут страницы входа, выхода и личного кабинета со списком бронирований.
"""

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from django.http import HttpResponse
from django.urls import reverse
from urllib.parse import urlencode

from mozilla_django_oidc.views import OIDCAuthenticationCallbackView, OIDCAuthenticationRequestView
from django.core.exceptions import SuspiciousOperation


class CustomOIDCCallbackView(OIDCAuthenticationCallbackView):
    """
    Кастомный коллбэк OIDC.
    1. Перенаправляет пользователя на сохраненную предыдущую страницу (next_url).
    2. Предотвращает ошибку SuspiciousOperation (код 400) при нажатии кнопки 'Назад' или F5.
    3. Использует замену истории (window.location.replace), чтобы экраны Keycloak
       не застревали в цепочке переходов кнопки 'Назад'.
    """

    def _render_replace_redirect(self, target_url):
        html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>Вход выполнен...</title>
  <script>
    (function() {{
      var target = "{target_url}";
      var startLen = parseInt(sessionStorage.getItem('auth_start_len') || '0', 10);
      var currentLen = window.history.length;
      var delta = (startLen > 0 && currentLen >= startLen) ? (currentLen - startLen) : 0;

      sessionStorage.removeItem('auth_start_len');

      if (delta > 0) {{
        sessionStorage.setItem('auth_completed_target', target);
        window.history.go(-delta);
      }} else {{
        window.location.replace(target);
      }}
    }})();
  </script>
  <noscript>
    <meta http-equiv="refresh" content="0;url={target_url}">
  </noscript>
</head>
<body style="font-family: sans-serif; text-align: center; padding-top: 4rem; color: #334155;">
  <p>Вход выполнен. Перенаправление... <a href="{target_url}">Нажмите здесь, если переход не произошёл</a></p>
</body>
</html>"""
        return HttpResponse(html)

    @property
    def success_url(self):
        # Пользователь успешно авторизован или зарегистрирован:
        # ни в коем случае не возвращаем его на страницу логина
        target = self.request.session.get("oidc_login_next", None)
        if not target or '/accounts/login' in target or '/oidc/' in target:
            target = reverse('equipment:list')
        return target

    def login_success(self):
        response = super().login_success()
        target_url = self.success_url
        html_response = self._render_replace_redirect(target_url)
        for key, value in response.cookies.items():
            html_response.cookies[key] = value
        return html_response

    def login_failure(self):
        if self.request.user.is_authenticated:
            return self._render_replace_redirect(self.success_url)
        messages.info(self.request, "Сессия авторизации недействительна или устарела.")
        return redirect('accounts:login')

    def get(self, request, *args, **kwargs):
        # Если пользователь уже авторизован (например, нажал 'Назад' в браузере)
        target = self.success_url
        if request.user.is_authenticated:
            return self._render_replace_redirect(target)

        try:
            return super().get(request, *args, **kwargs)
        except SuspiciousOperation:
            if request.user.is_authenticated:
                return self._render_replace_redirect(target)
            messages.info(request, "Сессия авторизации уже была завершена или устарела.")
            return redirect('accounts:login')
        except Exception:
            if request.user.is_authenticated:
                return self._render_replace_redirect(target)
            messages.info(request, "Произошла ошибка при обработке входа. Попробуйте войти снова.")
            return redirect('accounts:login')


class CustomOIDCAuthenticateView(OIDCAuthenticationRequestView):
    """
    Кастомный эндпоинт начала авторизации OIDC.
    Если пользователь уже авторизован или зарегистрирован, не отправляем его в Keycloak,
    а сразу возвращаем на целевую страницу.
    """
    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            target = request.GET.get('next') or reverse('equipment:list')
            if '/accounts/login' in target or '/oidc/' in target:
                target = reverse('equipment:list')
            return redirect(target)
        return super().get(request, *args, **kwargs)


def login_view(request):
    """
    Страница входа в систему.
    Сохраняет адрес предыдущей страницы (next_url), чтобы после авторизации
    пользователь вернулся именно туда, откуда пришел.
    """
    next_url = request.GET.get('next')
    if not next_url:
        referer = request.META.get('HTTP_REFERER', '')
        if referer and '/accounts/' not in referer and '/oidc/' not in referer:
            next_url = referer

    # Если уже залогинен или зарегистрирован — никогда не показываем форму входа
    if request.user.is_authenticated:
        target = next_url if (next_url and next_url != request.path and '/accounts/login' not in next_url) else reverse('equipment:list')
        return redirect(target)

    # На случай, если кто-то шлет POST-запрос с локальным паролем
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=email, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Добро пожаловать, {user.first_name or user.email}!")
            return redirect(next_url or 'equipment:list')
        else:
            messages.error(request, "Неверный email или пароль.")

    clean_next = next_url if (next_url and '/accounts/login' not in next_url) else reverse('equipment:list')

    return render(request, 'accounts/login.html', {
        'next_url': clean_next,
        'keycloak_login_url': settings.OIDC_OP_AUTHORIZATION_ENDPOINT,
    })


def logout_view(request):
    """
    Выход из системы (Single Logout).
    Завершает сессию внутри Django и делает редирект в Keycloak,
    чтобы там тоже закрыть авторизацию и вернуть пользователя на главную.
    """
    id_token = request.session.get('oidc_id_token')
    # Сбрасываем локальную джанговскую сессию
    logout(request)

    # Готовим параметры для Keycloak по стандарту OIDC RP-Initiated Logout
    redirect_uri = request.build_absolute_uri('/')
    if id_token:
        params = {
            'post_logout_redirect_uri': redirect_uri,
            'client_id': settings.OIDC_RP_CLIENT_ID,  # обязательно для Keycloak 26
            'id_token_hint': id_token,
        }
        keycloak_logout_url = f"{settings.OIDC_OP_LOGOUT_ENDPOINT}?{urlencode(params)}"
        return redirect(keycloak_logout_url)

    # Если входа через Keycloak не было (локальная сессия), сразу перенаправляем на главную
    return redirect('/')


@login_required
def profile_view(request):
    """
    Личный кабинет пользователя.
    Здесь студент или сотрудник видит свои данные (ФИО, email, группу),
    статус аккаунта (активен или заблокирован за просрочку),
    а также всю историю своих бронирований.
    """
    profile = getattr(request.user, 'profile', None)

    # Достаем все бронирования этого пользователя вместе с названиями оборудования
    bookings = request.user.bookings.select_related(
        'equipment', 'equipment__category'
    ).order_by('-created_at')

    return render(request, 'accounts/profile.html', {
        'profile': profile,
        'bookings': bookings,
    })
