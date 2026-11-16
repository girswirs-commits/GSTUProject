"""
Промежуточный слой (middleware) для управления кешированием страниц на стороне клиента.
Предотвращает показ страниц из bfcache (истории браузера) после выхода из учетной записи.
"""

import time

from django.contrib.auth import BACKEND_SESSION_KEY
from django.http import HttpResponseForbidden, JsonResponse
from django.utils.cache import add_never_cache_headers
from mozilla_django_oidc.middleware import SessionRefresh


class DisableClientSideCacheMiddleware:
    """
    Отключает кеширование динамических страниц браузером
    (Cache-Control: max-age=0, no-cache, no-store, must-revalidate, private),
    чтобы при нажатии кнопки 'Назад' после выхода из системы браузер не отображал
    устаревшее меню администратора, личные данные или закрытые разделы.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Не затрагиваем статические файлы (/static/), кешируем только динамические страницы
        if not request.path.startswith('/static/'):
            add_never_cache_headers(response)

        return response


class OIDCSessionRefresh(SessionRefresh):
    def process_request(self, request):
        expiration = request.session.get('oidc_id_token_expiration', 0)
        if (request.path.startswith('/api/') and request.user.is_authenticated
                and request.session.get(BACKEND_SESSION_KEY) == 'accounts.backends.KeycloakOIDCAuthenticationBackend'
                and expiration <= time.time()):
            return JsonResponse({'error': 'Unauthorized', 'detail': 'Срок подтверждения входа истёк.',
                                 'login_url': '/accounts/login/?refresh=1'}, status=401)
        if (
            request.user.is_authenticated
            and request.session.get(BACKEND_SESSION_KEY) == 'accounts.backends.KeycloakOIDCAuthenticationBackend'
            and request.path not in self.exempt_urls
            and request.method not in ('GET', 'HEAD', 'OPTIONS')
            and expiration <= time.time()
        ):
            # Нельзя выполнять POST со старыми полномочиями, пока GET не обновил вход.
            return HttpResponseForbidden('Срок подтверждения входа истёк. Обновите страницу и повторите действие.')
        return super().process_request(request)
