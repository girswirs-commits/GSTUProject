"""
Маршрутизация всех JSON API эндпоинтов системы.
"""

from django.urls import path
from . import views_auth, views_catalog, views_bookings, views_management, views_requests, views_equipment_admin

app_name = 'api'

urlpatterns = [
    path('manage/events/', views_management.admin_events, name='manage_events'),
    path('manage/stats/', views_management.admin_stats, name='manage_stats'),
    path('manage/users/import/', views_management.admin_import_users, name='manage_users_import'),
    path('manage/users/sync-jobs/', views_management.admin_sync_jobs, name='manage_users_sync_jobs'),
    # Аутентификация и текущий пользователь
    path('auth/csrf/', views_auth.get_csrf_token, name='csrf'),
    path('auth/me/', views_auth.get_current_user, name='me'),
    path('auth/logout/', views_auth.api_logout, name='logout'),

    # Каталог фонда
    path('categories/', views_catalog.list_categories, name='categories_list'),
    path('equipment/', views_catalog.list_equipment, name='equipment_list'),
    path('equipment/<int:pk>/', views_catalog.detail_equipment, name='equipment_detail'),
    path('batches/', views_catalog.list_batches, name='batches_list'),

    # Бронирование пользователями
    path('bookings/', views_bookings.bookings_collection, name='bookings_collection'),
    path('bookings/my/', views_bookings.bookings_collection, name='bookings_my'),
    path('bookings/<int:pk>/cancel/', views_bookings.cancel_booking, name='booking_cancel'),

    # Управление выдачей (Лаборант / Администратор)
    path('manage/loans/', views_management.admin_list_loans, name='manage_loans_list'),
    path('manage/loans/<int:pk>/issue/', views_management.admin_issue_loan, name='manage_loan_issue'),
    path('manage/loans/<int:pk>/return/', views_management.admin_return_loan, name='manage_loan_return'),
    path('manage/users/', views_management.admin_list_users, name='manage_users_list'),
    path('manage/users/<uuid:user_id>/block/', views_management.admin_block_user, name='manage_user_block'),
    path('manage/equipment/', views_equipment_admin.equipment_create, name='manage_equipment_create'),
    path('manage/equipment/<int:pk>/', views_equipment_admin.equipment_item, name='manage_equipment_item'),

    # Заявки на ремонт и закупку
    path('requests/', views_requests.requests_collection, name='requests_collection'),
    path('requests/<int:pk>/resolve/', views_requests.admin_resolve_request, name='request_resolve'),
]
