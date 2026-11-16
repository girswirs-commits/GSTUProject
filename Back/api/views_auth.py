"""
API эндпоинты аутентификации и профиля пользователя.
"""

from django.http import JsonResponse
from django.contrib.auth import logout
from django.middleware.csrf import get_token
from .decorators import require_GET, require_POST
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
        'first_name': user.first_name,
        'last_name': user.last_name,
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
    from urllib.parse import urlencode
    from django.conf import settings
    id_token = request.session.get('oidc_id_token')
    logout_url = settings.OIDC_OP_LOGOUT_ENDPOINT + '?' + urlencode({
        'id_token_hint': id_token, 'client_id': settings.OIDC_RP_CLIENT_ID,
        'post_logout_redirect_uri': settings.APP_ORIGIN + '/',
    }) if id_token else '/'
    logout(request)
    return JsonResponse({
        'status': 'ok',
        'logout_url': logout_url,
        'detail': 'Сессия успешно завершена'
    })
