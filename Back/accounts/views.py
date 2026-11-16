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


def safe_next(request, value, default='/equipment/'):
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
        if not self.request.user.is_authenticated:
            logout(self.request)
        messages.error(self.request, 'Вход не выполнен. Проверьте доступ и повторите вход.')
        return redirect('accounts:login')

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
                '<meta http-equiv="refresh" content="0;url=/equipment/">'
                '<script>window.location.replace("/equipment/");</script>'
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
    if request.user.is_authenticated:
        return redirect(next_url)
    return render(request, 'accounts/login.html', {'next_url': next_url})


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
    """
    Личный кабинет пользователя.
    Здесь студент или сотрудник видит свои данные (ФИО, email, группу),
    статус аккаунта (активен или заблокирован за просрочку),
    а также всю историю своих бронирований.
    """
    profile = getattr(request.user, 'profile', None)

    # Достаем все бронирования этого пользователя вместе с названиями оборудования
    bookings = request.user.loans.select_related(
        'equipment', 'equipment__category'
    ).order_by('-start_time')

    return render(request, 'accounts/profile.html', {
        'profile': profile,
        'bookings': bookings,
    })
