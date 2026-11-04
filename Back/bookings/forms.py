"""
Форма для создания бронирования оборудования.
Здесь мы собираем от пользователя даты и выбранную железку,
а также проверяем, чтобы даты были адекватными и прибор был свободен.
"""

from django import forms
from django.utils import timezone
from .models import Booking
from equipment.models import Equipment


class BookingForm(forms.ModelForm):
    # Связываем форму с моделью брони и настраиваем поля ввода (HTML-виджеты)
    class Meta:
        model = Booking
        fields = ['equipment', 'start_date', 'end_date']
        widgets = {
            # Выпадающий список оборудования
            'equipment': forms.Select(attrs={'class': 'form-select'}),
            # Календарики выбора даты (стандартный HTML5 date picker)
            'start_date': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control',
            }),
            'end_date': forms.DateInput(attrs={
                'type': 'date',
                'class': 'form-control',
            }),
        }
        labels = {
            'equipment': 'Оборудование',
            'start_date': 'Дата начала бронирования',
            'end_date': 'Дата окончания бронирования',
        }

    def __init__(self, *args, user=None, initial_equipment=None, **kwargs):
        """
        При создании формы подготавливаем данные:
        ограничиваем выбор оборудования и не даем выбирать даты в прошлом.
        """
        super().__init__(*args, **kwargs)
        # Запоминаем текущего пользователя, чтобы потом проверить его лимиты и блокировки
        self.user = user

        # В списке для выбора показываем только то, что работает и сейчас свободно
        self.fields['equipment'].queryset = Equipment.objects.filter(
            is_active=True,
            status='available'
        ).select_related('category')

        # Если мы пришли со страницы конкретного прибора — сразу подставляем его
        if initial_equipment:
            self.fields['equipment'].initial = initial_equipment

        # Ставим минимальную дату в календаре — сегодняшний день (в прошлое бронировать нельзя)
        today_str = timezone.now().date().isoformat()
        self.fields['start_date'].widget.attrs['min'] = today_str
        self.fields['end_date'].widget.attrs['min'] = today_str

    def clean(self):
        """
        Общая проверка формы.
        Создаем временный объект брони и прогоняем его через встроенные проверки модели Booking.
        """
        cleaned_data = super().clean()
        equipment = cleaned_data.get('equipment')
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')

        # Если все поля заполнены, вызываем clean самой модели Booking
        # Там проверяется пересечение дат с чужими бронями, блокировка студента и максимум в 14 дней
        if equipment and start_date and end_date and self.user:
            booking = Booking(
                user=self.user,
                equipment=equipment,
                start_date=start_date,
                end_date=end_date,
                status='active'
            )
            # Если что-то не так, booking.clean() выбросит ValidationError,
            # и форма покажет понятную ошибку прямо на странице
            booking.clean()

        return cleaned_data
