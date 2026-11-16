"""
Декораторы и утилиты для проверки авторизации и ролей в JSON API.
Авторизация проверяется строго по сессионной cookie (sessionid).
"""

import json
from functools import wraps
from django.http import JsonResponse


def api_login_required(view_func):
    """
    Проверяет наличие активной сессии пользователя (кука sessionid).
    Если пользователь не авторизован -> возвращает HTTP 401 Unauthorized с JSON.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({
                'error': 'Unauthorized',
                'detail': 'Требуется авторизация в системе',
                'login_url': '/accounts/login/'
            }, status=401)
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def api_admin_required(view_func):
    """
    Проверяет наличие активной сессии и роли администратора-лаборанта ('admin').
    Если сессии нет -> 401.
    Если пользователь обычный студент/преподаватель -> 403 Forbidden.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({
                'error': 'Unauthorized',
                'detail': 'Требуется авторизация в системе',
                'login_url': '/accounts/login/'
            }, status=401)
        if getattr(request.user, 'role', '') != 'admin' and not request.user.is_staff:
            return JsonResponse({
                'error': 'Forbidden',
                'detail': 'Доступ разрешён только администраторам кафедры'
            }, status=403)
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def parse_json_request(request):
    """
    Безопасный парсинг JSON тела запроса.
    """
    if request.body:
        try:
            return json.loads(request.body.decode('utf-8')), None
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None, JsonResponse({
                'error': 'Bad Request',
                'detail': 'Некорректный JSON в теле запроса'
            }, status=400)
    # Если данные пришли через стандартный form-urlencoded
    return request.POST.dict(), None
