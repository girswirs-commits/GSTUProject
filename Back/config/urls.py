"""
Главная карта маршрутов (URL) всего проекта.
Здесь мы собираем воедино адреса всех наших приложений:
админку, авторизацию, каталог техники, бронирование и импорт CSV.
"""

from django.contrib import admin
from django.db import connection
from django.db.utils import DatabaseError
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.urls import path, include
from django.shortcuts import redirect
from accounts.views import CustomOIDCCallbackView, CustomOIDCAuthenticateView, admin_login, logout_view

@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except DatabaseError:
        return JsonResponse({'status': 'unavailable'}, status=503)
    return JsonResponse({'status': 'ok'})


urlpatterns = [
    path('health/', health, name='health'),
    # Стандартная административная панель Django
    path('admin/login/', admin_login, name='admin_sso_login'),
    path('admin/logout/', logout_view, name='admin_sso_logout'),
    path('admin/', admin.site.urls),

    # JSON REST API
    path('api/', include('api.urls')),

    # Безопасный кастомный коллбэк OIDC (защита от F5 и повторных переходов с возвратом на previous page)
    path('oidc/callback/', CustomOIDCCallbackView.as_view(), name='oidc_authentication_callback'),

    # Защищенная инициализация OIDC (не пускает авторизованных пользователей в Keycloak)
    path('oidc/authenticate/', CustomOIDCAuthenticateView.as_view(), name='oidc_authentication_init'),

    # Служебные адреса библиотеки OIDC (для приема коллбэков от Keycloak)
    path('oidc/', include('mozilla_django_oidc.urls')),

    # Авторизация и профиль пользователя (/accounts/login/, /accounts/profile/)
    path('accounts/', include('accounts.urls')),

    # Каталог оборудования и заявки на ремонт/закупку
    path('equipment/', include('equipment.urls')),

    # Управление бронированием (создание, журнал лаборанта, отмена)
    path('bookings/', include('bookings.urls')),

    # Страница массовой загрузки студентов через CSV
    path('csv-import/', include('csv_import.urls')),
    path('csv/upload/', lambda request: redirect('csv_import:upload'), name='csv_upload_alias'),

    # Если пользователь заходит просто на главную страницу '/', сразу перекидываем в каталог
    path('', lambda request: redirect('equipment:list'), name='home'),
]
