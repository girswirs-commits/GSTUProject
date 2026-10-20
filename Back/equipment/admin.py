from django.contrib import admin

# Register your models here.

from django.contrib import admin
from .models import Category, Equipment, EquipmentRequest

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name',)

@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'inventory_number', 'status', 'available_quantity', 'is_manual')
    list_filter = ('category', 'status', 'is_manual')
    search_fields = ('name', 'inventory_number')

@admin.register(EquipmentRequest)
class EquipmentRequestAdmin(admin.ModelAdmin):
    list_display = ('title', 'quantity', 'purpose', 'full_name', 'group_name', 'created_at', 'is_processed')
    list_filter = ('purpose', 'is_processed', 'created_at')
    search_fields = ('title', 'full_name', 'group_name')