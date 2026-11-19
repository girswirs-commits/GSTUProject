"""Серверный OIDC-вход, безопасные redirect и завершение сессии."""
import logging
from urllib.parse import urlencode, urlsplit

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import SuspiciousOperation
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST
from mozilla_django_oidc.views import OIDCAuthenticationCallbackView, OIDCAuthenticationRequestView
from requests.exceptions import RequestException

logger = logging.getLogger(__name__)


def safe_next(request, value, default='/'):
    if not isinstance(value, str) or not url_has_allowed_host_and_scheme(
        value, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
    ):
        return default
    if urlsplit(value).path.startswith(('/accounts/login', '/oidc/', '/admin/login')):
        return default
    return value


class CustomOIDCCallbackView(OIDCAuthenticationCallbackView):
    @property
    def success_url(self):
        return safe_next(self.request, self.request.session.get('oidc_login_next'))

    def login_success(self):
        response = super().login_success()
        self.request.session.pop('oidc_login_next', None)
        expiration = self.request.session.get('oidc_verified_exp')
        if expiration and expiration > 0:
            current_exp = self.request.session.get('oidc_id_token_expiration')
            if current_exp and current_exp > 0:
                self.request.session['oidc_id_token_expiration'] = min(current_exp, expiration)
            else:
                self.request.session['oidc_id_token_expiration'] = expiration
        return response

    def login_failure(self):
        id_token = self.request.session.get('oidc_id_token')
        user = getattr(self, 'user', None)
        if user is None and id_token:
            try:
                import jwt
                from django.contrib.auth import get_user_model
                payload = jwt.decode(id_token, options={"verify_signature": False})
                sub = payload.get('sub')
                if sub:
                    user = get_user_model().objects.filter(keycloak_id=str(sub)).first()
            except Exception:
                pass

        is_blocked = bool(user and getattr(user, 'is_blocked', False))
        blocked_reason = getattr(user, 'blocked_reason', '') if is_blocked else ''

        logout(self.request)

        params = {
            'client_id': settings.OIDC_RP_CLIENT_ID,
            'post_logout_redirect_uri': settings.APP_ORIGIN + '/accounts/login/',
        }
        if id_token:
            params['id_token_hint'] = id_token
        sso_logout_url = settings.OIDC_OP_LOGOUT_ENDPOINT + '?' + urlencode(params)
        retry_url = '/accounts/login/'

        if is_blocked:
            title = 'Учётная запись заблокирована'
            message_text = 'Учётная запись заблокирована. Обратитесь к администратору.'
        else:
            title = 'Ошибка входа'
            message_text = 'Вход не выполнен. Проверьте доступ и повторите вход.'

        from django.utils.html import escape
        reason_html = f'<div class="reason"><strong>Причина:</strong> {escape(blocked_reason)}</div>' if blocked_reason else ''

        html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{escape(title)}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background-color: #f5f6f8;
            color: #2c3e50;
            display: flex;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            margin: 0;
            padding: 20px;
            box-sizing: border-box;
        }}
        .error-card {{
            background: #fff;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
            padding: 36px 32px;
            max-width: 480px;
            width: 100%;
            text-align: center;
        }}
        .error-icon {{
            font-size: 48px;
            margin-bottom: 16px;
            line-height: 1;
        }}
        h1 {{
            font-size: 22px;
            margin: 0 0 12px;
            color: #c0392b;
            font-weight: 600;
        }}
        p {{
            font-size: 15px;
            line-height: 1.5;
            color: #555;
            margin: 0 0 24px;
        }}
        .reason {{
            background: #fdf2f2;
            border-left: 4px solid #e74c3c;
            padding: 10px 14px;
            margin: -8px 0 20px;
            text-align: left;
            font-size: 14px;
            color: #721c24;
            border-radius: 4px;
        }}
        .actions {{
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        .btn {{
            display: inline-block;
            padding: 12px 20px;
            border-radius: 8px;
            font-size: 14px;
            font-weight: 500;
            text-decoration: none;
            transition: background 0.2s, opacity 0.2s;
            cursor: pointer;
            text-align: center;
        }}
        .btn-primary {{
            background-color: #3498db;
            color: #fff;
        }}
        .btn-primary:hover {{
            background-color: #2980b9;
        }}
        .btn-secondary {{
            background-color: #ecf0f1;
            color: #2c3e50;
        }}
        .btn-secondary:hover {{
            background-color: #bdc3c7;
        }}
        .btn-outline {{
            background: transparent;
            border: 1px solid #dcdde1;
            color: #7f8c8d;
        }}
        .btn-outline:hover {{
            background-color: #f8f9fa;
            color: #2c3e50;
        }}
    </style>
</head>
<body>
    <div class="error-card">
        <div class="error-icon">🚫</div>
        <h1>{escape(title)}</h1>
        <p>{escape(message_text)}</p>
        {reason_html}
        <div class="actions">
            <a href="{escape(retry_url)}" class="btn btn-primary">Повторить попытку входа</a>
            <a href="{escape(sso_logout_url)}" class="btn btn-secondary">Сменить аккаунт (выход из Keycloak)</a>
            <a href="/" class="btn btn-outline">На главную</a>
        </div>
    </div>
</body>
</html>"""
        return HttpResponse(html, status=403, content_type='text/html; charset=utf-8')

    def get(self, request, *args, **kwargs):
        try:
            return super().get(request)
        except RequestException as exc:
            # Текст HTTP-ошибки библиотеки может содержать body token endpoint.
            status = exc.response.status_code if getattr(exc, 'response', None) is not None else None
            logger.warning('Ошибка соединения OIDC: %s HTTP %s', type(exc).__name__, status)
            logout(request)
            if status is not None and 400 <= status < 500:
                return HttpResponse('Вход отклонён сервером авторизации. Повторите вход.', status=400)
            return HttpResponse('Сервис входа временно недоступен. Повторите вход.', status=503)
        except SuspiciousOperation as exc:
            logger.warning('Некорректное состояние OIDC сессии или повторный вход: %s', exc)
            # Внимание: если пользователь нажал стрелочку "Назад" в браузере, сессия OIDC уже была использована.
            # Мы НЕ вызываем logout(request), чтобы не разрушать сессию авторизованного пользователя!
            # Возвращаем status=400 со скриптом автоматического возврата в приложение.
            return HttpResponse(
                '<!DOCTYPE html><html><head>'
                '<meta http-equiv="refresh" content="0;url=/">'
                '<script>window.location.replace("/");</script>'
                '</head><body><p>Перенаправление в каталог...</p></body></html>',
                status=400,
                content_type='text/html; charset=utf-8',
            )
        except Exception as exc:
            logger.exception('Непредвиденная ошибка при обработке OIDC callback: %s', exc)
            if not request.user.is_authenticated:
                logout(request)
            messages.error(request, 'Произошла ошибка при входе. Пожалуйста, повторите попытку.')
            return redirect('accounts:login')


class CustomOIDCAuthenticateView(OIDCAuthenticationRequestView):
    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(safe_next(request, request.GET.get('next')))
        return super().get(request)


@require_GET
def login_view(request):
    next_url = safe_next(request, request.GET.get('next'))
    if request.GET.get('refresh') == '1':
        import time
        if request.session.get('oidc_id_token_expiration', 0) <= time.time():
            logout(request)
    if request.user.is_authenticated:
        return redirect(next_url)
    return redirect(reverse('oidc_authentication_init') + '?' + urlencode({'next': next_url}))


@require_GET
def admin_login(request):
    if request.user.is_authenticated and not request.user.is_staff:
        return HttpResponseForbidden('Для входа в админку нужна роль admin.')
    target = safe_next(request, request.GET.get('next'), '/admin/')
    return redirect(reverse('oidc_authentication_init') + '?' + urlencode({'next': target}))


@require_POST
def logout_view(request):
    id_token = request.session.get('oidc_id_token')
    logout(request)
    params = {
        'post_logout_redirect_uri': settings.APP_ORIGIN + '/',
        'client_id': settings.OIDC_RP_CLIENT_ID,
    }
    if id_token:
        params['id_token_hint'] = id_token
    return redirect(settings.OIDC_OP_LOGOUT_ENDPOINT + '?' + urlencode(params))


@login_required
def profile_view(request):
    return redirect('/profile.html')
