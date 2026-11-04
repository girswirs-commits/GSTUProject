"""
Настройки отображения бронирований в стандартной панели администратора Django (/admin/).
Здесь настраиваются фильтры, поиск и колонки таблицы бронирований.
"""

from django.contrib import admin
from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    # Колонки в общем списке бронирований
    list_display = ('id', 'equipment', 'user', 'start_date', 'end_date', 'status', 'created_at')

    # Боковые фильтры по статусу и датам
    list_filter = ('status', 'start_date', 'end_date', 'created_at')

    # Поиск по названию оборудования, инвентарнику и данным пользователя
    search_fields = (
        'equipment__name',
        'equipment__inventory_number',
        'user__email',
        'user__first_name',
        'user__last_name'
    )

    # Позволяет менять статус брони прямо в списке без захода внутрь каждой записи
    list_editable = ('status',)

    # Удобная панель навигации по годам и месяцам начала бронирования
    date_hierarchy = 'start_date'
