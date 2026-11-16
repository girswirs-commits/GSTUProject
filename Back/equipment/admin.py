"""
Регистрация моделей каталога оборудования и методичек в панели администратора Django.
"""

from django.contrib import admin
from .models import Category, Equipment, InventoryBatch, EquipmentRequest


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'created_at')
    search_fields = ('name',)


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'serial_num', 'category', 'status', 'condition', 'created_at')
    list_filter = ('category', 'status', 'condition')
    search_fields = ('name', 'serial_num')
    list_editable = ('status', 'condition')


@admin.register(InventoryBatch)
class InventoryBatchAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category', 'available_quantity', 'total_quantity', 'created_at')
    list_filter = ('category',)
    search_fields = ('name',)
    readonly_fields = ('available_quantity', 'total_quantity')


@admin.register(EquipmentRequest)
class EquipmentRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'request_type', 'user', 'equipment', 'requested_item_name', 'status', 'created_at')
    list_filter = ('request_type', 'status', 'created_at')
    search_fields = ('requested_item_name', 'description', 'user__email')
    readonly_fields = tuple(field.name for field in EquipmentRequest._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
