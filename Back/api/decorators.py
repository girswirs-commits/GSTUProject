"""
Декораторы и утилиты для проверки авторизации и ролей в JSON API.
Авторизация проверяется строго по сессионной cookie (sessionid).
"""

import json
from functools import wraps
from django.http import JsonResponse
from django.core.exceptions import ValidationError, PermissionDenied, ObjectDoesNotExist
from django.db import IntegrityError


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
    Если пользователь заблокирован -> 403 'Учётная запись заблокирована'.
    Если пользователь обычный студент/преподаватель -> 403 'Недостаточно прав'.
    """
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({
                'error': 'Unauthorized',
                'detail': 'Требуется авторизация в системе',
                'login_url': '/accounts/login/'
            }, status=401)
        if getattr(request.user, 'is_blocked', False):
            return JsonResponse({
                'error': 'Forbidden',
                'detail': 'Учётная запись заблокирована'
            }, status=403)
        if getattr(request.user, 'role', '') != 'admin':
            return JsonResponse({
                'error': 'Forbidden',
                'detail': 'Недостаточно прав'
            }, status=403)
        return view_func(request, *args, **kwargs)
    return _wrapped_view


def parse_json_request(request):
    try:
        payload = json.loads(request.body.decode('utf-8')) if request.body else {}
        if not isinstance(payload, dict):
            raise ValueError
        return payload, None
    except (ValueError, UnicodeDecodeError):
        return None, JsonResponse({'error': 'Bad Request', 'detail': 'Ожидается JSON-объект'}, status=400)


def positive_integer(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > 2147483647:
        raise ValidationError(f'{name}: требуется положительное целое число.')
    return value


def multi_values(request, name):
    """?x=a&x=b и/или ?x=a,b -> список непустых строк без дублей (порядок сохраняется)."""
    out = []
    for raw in request.GET.getlist(name):
        for part in raw.split(','):
            part = part.strip()
            if part and part not in out:
                out.append(part)
    return out


def int_list(request, name):
    """Разбор списка положительных int из query-параметра."""
    values = multi_values(request, name)
    for v in values:
        if not v.isdecimal() or int(v) > 2147483647 or int(v) < 1:
            raise ValidationError(f'Некорректный {name}.')
    return [int(v) for v in values]


def choice_list(request, name, choices):
    """Разбор и валидация списка допустимых значений из query-параметра."""
    values = multi_values(request, name)
    allowed = dict(choices)
    for v in values:
        if v not in allowed:
            raise ValidationError(f'Некорректный {name}.')
    return values


def text_field(payload, name, required=False, max_length=10000):
    value = payload.get(name, '')
    if value is None and not required:
        return ''
    if not isinstance(value, str) or len(value) > max_length or (required and not value.strip()):
        raise ValidationError(f'{name}: требуется непустая строка длиной до {max_length} символов.')
    return value.strip()


def api_errors(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        try:
            return view(*args, **kwargs)
        except ValidationError as exc:
            return JsonResponse({'error': 'Bad Request', 'detail': ' '.join(exc.messages)}, status=400)
        except PermissionDenied as exc:
            return JsonResponse({'error': 'Forbidden', 'detail': str(exc)}, status=403)
        except ObjectDoesNotExist:
            return JsonResponse({'error': 'Not Found', 'detail': 'Запись не найдена'}, status=404)
        except IntegrityError:
            return JsonResponse({'error': 'Conflict', 'detail': 'Операция конфликтует с текущим состоянием данных.'}, status=409)
    return wrapped


def csrf_failure(request, reason=''):
    return JsonResponse({'error': 'Forbidden', 'detail': 'Проверка CSRF не пройдена. Обновите страницу.'}, status=403)


def require_http_methods(methods):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if request.method not in methods:
                response = JsonResponse({'error': 'Method Not Allowed', 'detail': 'Метод не поддерживается.'}, status=405)
                response['Allow'] = ', '.join(methods)
                return response
            return view(request, *args, **kwargs)
        return wrapped
    return decorator


require_GET = require_http_methods(['GET'])
require_POST = require_http_methods(['POST'])
