"""
Представления (views) для аккаунтов пользователей.
Здесь живут страницы входа, выхода и личного кабинета со списком бронирований.
"""

from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
from urllib.parse import urlencode


def login_view(request):
    """
    Страница входа в систему.
    Показывает аккуратную кнопку входа через Keycloak (SSO).
    Если пользователь уже залогинен — сразу отправляем его смотреть каталог.
    """
    if request.user.is_authenticated:
        return redirect('equipment:list')

    # На случай, если кто-то шлет POST-запрос с локальным паролем
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=email, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Добро пожаловать, {user.first_name or user.email}!")
            next_url = request.GET.get('next', 'equipment:list')
            return redirect(next_url)
        else:
            messages.error(request, "Неверный email или пароль.")

    return render(request, 'accounts/login.html', {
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
    params = {
        'post_logout_redirect_uri': redirect_uri,
        'client_id': settings.OIDC_RP_CLIENT_ID,  # обязательно для Keycloak 26
    }
    if id_token:
        params['id_token_hint'] = id_token

    keycloak_logout_url = f"{settings.OIDC_OP_LOGOUT_ENDPOINT}?{urlencode(params)}"
    return redirect(keycloak_logout_url)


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
