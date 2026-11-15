"""
Форма для подачи заявок на ремонт и закупку оборудования.
"""

from django import forms
from .models import EquipmentRequest, Equipment


class EquipmentRequestForm(forms.ModelForm):
    class Meta:
        model = EquipmentRequest
        fields = ['request_type', 'equipment', 'requested_item_name', 'description']
        widgets = {
            'request_type': forms.Select(attrs={'class': 'form-select'}),
            'equipment': forms.Select(attrs={'class': 'form-select'}),
            'requested_item_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Например: Осциллограф Rigol или Logic Analyzer 16ch'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Опишите неисправность или обоснуйте необходимость закупки...'
            }),
        }
        labels = {
            'request_type': 'Тип заявки',
            'equipment': 'Оборудование (для ремонта)',
            'requested_item_name': 'Наименование (для нового оборудования)',
            'description': 'Обоснование или описание неисправности',
        }

    def clean(self):
        cleaned_data = super().clean()
        req_type = cleaned_data.get('request_type')
        equipment = cleaned_data.get('equipment')
        item_name = cleaned_data.get('requested_item_name')

        if req_type == 'repair' and not equipment:
            self.add_error('equipment', 'Для заявки на ремонт обязательно выберите конкретное оборудование.')
        if req_type == 'new' and not item_name:
            self.add_error('requested_item_name', 'Для закупки нового оборудования укажите наименование.')
        return cleaned_data
