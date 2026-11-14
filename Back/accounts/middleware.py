"""
Промежуточный слой (middleware) для управления кешированием страниц на стороне клиента.
Предотвращает показ страниц из bfcache (истории браузера) после выхода из учетной записи.
"""

from django.utils.cache import add_never_cache_headers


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
