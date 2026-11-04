"""
Маршруты (URL) приложения accounts.
Отвечают за вход, выход и личный кабинет пользователя.
"""

from django.urls import path
from . import views

# Имя пространства имен, чтобы обращаться как 'accounts:login'
app_name = 'accounts'

urlpatterns = [
    # Страница входа в систему (кнопка входа через Keycloak SSO)
    path('login/', views.login_view, name='login'),

    # Выход из системы (сброс сессии в Django и Keycloak)
    path('logout/', views.logout_view, name='logout'),

    # Личный кабинет текущего пользователя
    path('profile/', views.profile_view, name='profile'),
]
