"""
Регистрация моделей оборудования в панели администратора Django.
Позволяет лаборанту быстро добавлять новые железки, менять категории
и управлять статусами прямо из админки.
"""

from django.contrib import admin
from .models import Category, Equipment, EquipmentRequest


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'equipment_count')
    # При вводе названия slug будет генерироваться автоматически на лету
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)

    # Показываем прямо в списке, сколько приборов привязано к этой категории
    def equipment_count(self, obj):
        return obj.equipment.count()
    equipment_count.short_description = 'Количество единиц'


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'inventory_number', 'category', 'status', 'is_active')
    list_filter = ('category', 'status', 'is_active')
    search_fields = ('name', 'inventory_number', 'description')
    # Разрешаем менять статус и видимость прямо в таблице без захода внутрь записи
    list_editable = ('status', 'is_active')


@admin.register(EquipmentRequest)
class EquipmentRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'request_type', 'user', 'status', 'created_at')
    list_filter = ('request_type', 'status', 'created_at')
    search_fields = ('title', 'description', 'user__email', 'user__first_name', 'user__last_name')
    # Можно менять статус заявки прямо в общем списке
    list_editable = ('status',)
