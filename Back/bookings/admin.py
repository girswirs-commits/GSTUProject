"""
Настройки отображения журнала выдач в панели администратора Django.
"""

from django.contrib import admin
from .models import LoanJournal


@admin.register(LoanJournal)
class LoanJournalAdmin(admin.ModelAdmin):
    list_display = ('id', 'get_item', 'user', 'quantity', 'start_time', 'due_time', 'actual_issued_at', 'returned_at', 'status')
    list_filter = ('status', 'start_time', 'due_time')
    search_fields = ('equipment__name', 'equipment__serial_num', 'inventory_batch__name', 'user__email')
    list_editable = ('status',)
    date_hierarchy = 'start_time'

    @admin.display(description='Предмет выдачи')
    def get_item(self, obj):
        if obj.equipment:
            return f"Оборудование: {obj.equipment.name} [#{obj.equipment.serial_num}]"
        if obj.inventory_batch:
            return f"Методичка: {obj.inventory_batch.name}"
        return "Не указан"
