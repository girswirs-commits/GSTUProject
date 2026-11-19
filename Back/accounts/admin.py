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
    readonly_fields = tuple(field.name for field in User._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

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
        from bookings.services import set_blocked
        from django.core.exceptions import ValidationError
        from django.contrib import messages
        for user in queryset:
            try:
                set_blocked(user.pk, actor=request.user, is_blocked=True, reason='Блокировка через панель администратора')
            except ValidationError as exc:
                self.message_user(request, f'Ошибка для {user.email}: {" ".join(exc.messages)}', level=messages.ERROR)

    @admin.action(description='Разблокировать выбранных пользователей')
    def unblock_users(self, request, queryset):
        from bookings.services import set_blocked
        for user in queryset:
            set_blocked(user.pk, actor=request.user, is_blocked=False)
