"""
Форма для подачи заявок на оборудование.
Позволяет студентам и преподавателям через красивую веб-форму
запросить покупку нового оборудования или сдать сломанное в ремонт.
"""

from django import forms
from .models import EquipmentRequest


class EquipmentRequestForm(forms.ModelForm):
    class Meta:
        model = EquipmentRequest
        # Поля, которые заполняет сам пользователь
        fields = ['request_type', 'title', 'description']

        # Добавляем HTML-классы и плейсхолдеры для красивого отображения в стилях Bootstrap/CSS
        widgets = {
            'request_type': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Например: Raspberry Pi 5 8GB или Паяльная станция T12'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Укажите цель закупки / описание неисправности и номер лабораторной работы...'
            }),
        }

        # Человеческие названия полей над инпутами
        labels = {
            'request_type': 'Тип заявки',
            'title': 'Наименование оборудования / узла',
            'description': 'Обоснование или описание проблемы',
        }
