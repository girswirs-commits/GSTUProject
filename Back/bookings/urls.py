"""
Маршруты (URL) для бронирования оборудования.
Определяет веб-адреса для создания брони, личного кабинета со списком броней,
отмены и панели администратора для выдачи/приема железок.
"""

from django.urls import path
from . import views

# Пространство имен для ссылок (например, {% url 'bookings:create' %})
app_name = 'bookings'

urlpatterns = [
    # Оформление новой брони
    path('', views.my_bookings, name='index'),
    path('create/', views.booking_create, name='create'),
    # Мои бронирования (для обычного пользователя)
    path('my/', views.my_bookings, name='my_bookings'),
    # Отмена бронирования
    path('<int:pk>/cancel/', views.booking_cancel, name='cancel'),
    # Панель управления бронями кафедры (для админа)
    path('manage/', views.admin_bookings, name='admin_bookings'),
    # Быстрые кнопки в панели админа: выдать оборудование или принять назад
    path('<int:pk>/action/<str:action>/', views.booking_status_action, name='action'),
]
