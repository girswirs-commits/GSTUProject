"""
Настройка отображения пользователей в стандартной панели администратора Django.
Здесь мы связываем модель User с UserProfile в одном окне,
а также добавляем кнопки быстрой блокировки и разблокировки студентов.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, UserProfile


# Показываем блок профиля (роль, группа, статус блокировки) прямо на странице пользователя
class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Профиль пользователя'
    fields = ('role', 'group_name', 'is_blocked', 'block_reason', 'keycloak_id')


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    # Встраиваем инлайн-профиль
    inlines = (UserProfileInline,)

    # Колонки в таблице списка пользователей
    list_display = ('email', 'first_name', 'last_name', 'get_role', 'get_is_blocked', 'is_staff')
    # Фильтры в правой колонке
    list_filter = ('profile__role', 'profile__is_blocked', 'is_staff', 'is_active')
    # Поиск по почте, имени и учебной группе
    search_fields = ('email', 'first_name', 'last_name', 'profile__group_name')
    ordering = ('email',)

    # Поля формы редактирования пользователя
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Персональная информация', {'fields': ('first_name', 'last_name')}),
        ('Права доступа', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Важные даты', {'fields': ('last_login', 'date_joined')}),
    )

    # Поля при создании нового пользователя вручную
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'first_name', 'last_name', 'password'),
        }),
    )

    # Отображаем роль из профиля в общей таблице
    @admin.display(description='Роль')
    def get_role(self, obj):
        return obj.profile.get_role_display() if hasattr(obj, 'profile') else '-'

    # Отображаем иконку статуса блокировки (галочка/крестик)
    @admin.display(description='Блокировка', boolean=True)
    def get_is_blocked(self, obj):
        return obj.profile.is_blocked if hasattr(obj, 'profile') else False


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    """Отдельный просмотр профилей с массовыми действиями блокировки."""
    list_display = ('user', 'role', 'group_name', 'is_blocked', 'keycloak_id')
    list_filter = ('role', 'is_blocked')
    search_fields = ('user__email', 'user__first_name', 'user__last_name', 'group_name', 'keycloak_id')
    actions = ['unblock_users', 'block_users']
    readonly_fields = ('user', 'role', 'keycloak_id', 'group_name')

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    # Быстрое действие: снять блокировку с выбранных студентов в один клик
    @admin.action(description='Разблокировать выбранных пользователей')
    def unblock_users(self, request, queryset):
        queryset.update(is_blocked=False, block_reason=None)
        self.message_user(request, "Выбранные пользователи успешно разблокированы.")

    # Быстрое действие: заблокировать выбранных пользователей
    @admin.action(description='Заблокировать выбранных пользователей')
    def block_users(self, request, queryset):
        queryset.update(is_blocked=True, block_reason="Блокировка администратором")
        self.message_user(request, "Выбранные пользователи заблокированы.")
