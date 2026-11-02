from django.contrib import admin
from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user_email', 'get_full_name', 'role', 'group_name', 'is_blocked')
    list_filter = ('role', 'is_blocked')
    search_fields = ('user__email', 'user__username', 'user__first_name', 'user__last_name', 'group_name')

    def user_email(self, obj):
        return obj.user.email
    user_email.short_description = 'Email'

    def get_full_name(self, obj):
        return obj.user.get_full_name() or '—'
    get_full_name.short_description = 'ФИО'