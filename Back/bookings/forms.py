"""
Форма для создания бронирования оборудования или партии методичек.
"""

from django import forms
from django.utils import timezone
from datetime import time, datetime
from .models import LoanJournal
from equipment.models import Equipment, InventoryBatch


class BookingForm(forms.ModelForm):
    start_date = forms.DateField(
        label='Дата начала бронирования',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    end_date = forms.DateField(
        label='Дата окончания бронирования',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )

    class Meta:
        model = LoanJournal
        fields = ['equipment', 'inventory_batch', 'quantity']
        widgets = {
            'equipment': forms.Select(attrs={'class': 'form-select'}),
            'inventory_batch': forms.Select(attrs={'class': 'form-select'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'value': 1}),
        }
        labels = {
            'equipment': 'Штучное оборудование',
            'inventory_batch': 'Партия методичек / материалов',
            'quantity': 'Количество экземпляров',
        }

    def __init__(self, *args, user=None, initial_equipment=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

        self.fields['equipment'].required = False
        self.fields['inventory_batch'].required = False
        self.fields['quantity'].required = False
        self.fields['quantity'].initial = 1
        self.fields['equipment'].queryset = Equipment.objects.filter(
            status='available',
            condition='ok'
        ).select_related('category')
        self.fields['inventory_batch'].queryset = InventoryBatch.objects.filter(
            available_quantity__gt=0
        ).select_related('category')

        if initial_equipment:
            self.fields['equipment'].initial = initial_equipment

    def clean(self):
        cleaned_data = super().clean()
        equipment = cleaned_data.get('equipment')
        batch = cleaned_data.get('inventory_batch')
        start_d = cleaned_data.get('start_date')
        end_d = cleaned_data.get('end_date')

        if not cleaned_data.get('quantity'):
            cleaned_data['quantity'] = 1
            self.instance.quantity = 1

        if not equipment and not batch:
            raise forms.ValidationError("Необходимо выбрать либо оборудование, либо партию методичек.")
        if equipment and batch:
            raise forms.ValidationError("Нельзя выбрать одновременно и оборудование, и методичку в одной брони.")

        if start_d and end_d:
            # Преобразуем DateField в DateTimeField (начало дня и конец дня)
            tz = timezone.get_current_timezone()
            start_dt = timezone.make_aware(datetime.combine(start_d, time(9, 0)), tz)
            end_dt = timezone.make_aware(datetime.combine(end_d, time(18, 0)), tz)
            self.instance.start_time = start_dt
            self.instance.due_time = end_dt

        return cleaned_data
