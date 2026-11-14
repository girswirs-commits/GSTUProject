"""
Маршруты (URL) каталога оборудования и заявок.
"""

from django.urls import path
from . import views

app_name = 'equipment'

urlpatterns = [
    # Главная страница каталога техники с поиском и категориями
    path('', views.equipment_list, name='list'),

    # Подробная карточка одного прибора по его ID
    path('<int:pk>/', views.equipment_detail, name='detail'),

    # Список заявок на закупку/ремонт
    path('requests/', views.requests_list, name='requests_list'),

    # Форма подачи новой заявки
    path('requests/new/', views.request_create, name='request_create'),

    # Смена статуса заявки админом (одобрено/отклонено/готово)
    path('requests/<int:pk>/status/', views.request_status_update, name='request_status_update'),
]
