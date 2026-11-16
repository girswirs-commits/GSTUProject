"""
Настройка отображения пользователей app.users в панели администратора Django.
"""

from django.contrib import admin
from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('email', 'role', 'group_name', 'is_blocked', 'keycloak_id', 'created_at')
    list_filter = ('role', 'is_blocked')
    search_fields = ('email', 'group_name', 'keycloak_id', 'blocked_reason')
    ordering = ('email',)
    readonly_fields = ('id', 'created_at', 'updated_at')

    fieldsets = (
        ('Основная информация', {
            'fields': ('id', 'email', 'role', 'group_name', 'keycloak_id')
        }),
        ('Блокировка', {
            'fields': ('is_blocked', 'blocked_reason', 'blocked_at')
        }),
        ('Служебные даты', {
            'fields': ('created_at', 'updated_at')
        }),
    )

    actions = ['block_users', 'unblock_users']

    @admin.action(description='Заблокировать выбранных пользователей')
    def block_users(self, request, queryset):
        queryset.update(is_blocked=True, blocked_reason='Блокировка через панель администратора')

    @admin.action(description='Разблокировать выбранных пользователей')
    def unblock_users(self, request, queryset):
        queryset.update(is_blocked=False, blocked_reason=None, blocked_at=None)
