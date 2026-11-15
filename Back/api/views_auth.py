"""
API эндпоинты аутентификации и профиля пользователя.
"""

from django.http import JsonResponse
from django.contrib.auth import logout
from django.middleware.csrf import get_token
from django.views.decorators.http import require_GET, require_POST
from .decorators import api_login_required


@require_GET
def get_csrf_token(request):
    """
    Получение CSRF токена для безопасных POST/PUT/DELETE запросов с фронтенда.
    """
    token = get_token(request)
    return JsonResponse({'csrf_token': token})


@require_GET
@api_login_required
def get_current_user(request):
    """
    Получение информации о текущем авторизованном пользователе (по куке sessionid).
    """
    user = request.user
    return JsonResponse({
        'id': str(user.id),
        'email': user.email,
        'keycloak_id': user.keycloak_id,
        'role': user.role,
        'is_admin': user.role == 'admin',
        'group_name': user.group_name,
        'is_blocked': user.is_blocked,
        'blocked_reason': user.blocked_reason,
        'blocked_at': user.blocked_at.isoformat() if user.blocked_at else None,
        'created_at': user.created_at.isoformat() if getattr(user, 'created_at', None) else None,
    })


@require_POST
@api_login_required
def api_logout(request):
    """
    Завершение сессии пользователя в системе (очистка sessionid).
    """
    logout(request)
    return JsonResponse({
        'status': 'ok',
        'detail': 'Сессия успешно завершена'
    })
