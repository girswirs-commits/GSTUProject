"""
Настройки отображения журнала выдач в панели администратора Django.
"""

from django.contrib import admin
from .models import LoanJournal, AuditEvent


@admin.register(LoanJournal)
class LoanJournalAdmin(admin.ModelAdmin):
    list_display = ('id', 'get_item', 'user', 'quantity', 'start_time', 'due_time', 'actual_issued_at', 'returned_at', 'status')
    list_filter = ('status', 'start_time', 'due_time')
    search_fields = ('equipment__name', 'equipment__serial_num', 'inventory_batch__name', 'user__email')
    readonly_fields = tuple(field.name for field in LoanJournal._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
    date_hierarchy = 'start_time'

    @admin.display(description='Предмет выдачи')
    def get_item(self, obj):
        if obj.equipment:
            return f"Оборудование: {obj.equipment.name} [#{obj.equipment.serial_num}]"
        if obj.inventory_batch:
            return f"Методичка: {obj.inventory_batch.name}"
        return "Не указан"


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ('id', 'created_at', 'actor', 'action', 'loan_id', 'target_user_id', 'request_id', 'previous_status', 'new_status')
    readonly_fields = tuple(field.name for field in AuditEvent._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
