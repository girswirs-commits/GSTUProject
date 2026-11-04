"""
Главная карта маршрутов (URL) всего проекта.
Здесь мы собираем воедино адреса всех наших приложений:
админку, авторизацию, каталог техники, бронирование и импорт CSV.
"""

from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect

urlpatterns = [
    # Стандартная административная панель Django
    path('admin/', admin.site.urls),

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

    # Если пользователь заходит просто на главную страницу '/', сразу перекидываем в каталог
    path('', lambda request: redirect('equipment:list'), name='home'),
]
