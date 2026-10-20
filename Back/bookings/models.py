from django.db import models

# Create your models here.

from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import timedelta
from equipment.models import Equipment
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import RangeOperators, DateRangeField
from django.db.models import Func


class DateRange(Func):
    """Кастомная функция для создания daterange(start_date, end_date, '[]') в PostgreSQL"""
    function = 'daterange'
    output_field = DateRangeField()


class Booking(models.Model):
    STATUS_CHOICES = [
        ('active', 'Забронировано'),
        ('issued', 'Выдано на руки'),
        ('returned', 'Возвращено'),
        ('cancelled', 'Отменено'),
        ('expired', 'Просрочено / Неявка'),
    ]

    CONDITION_CHOICES = [
        ('good', 'Исправно'),
        ('damaged_body', 'Повреждён корпус'),
        ('broken', 'Неисправно'),
        ('lost', 'Утеряно'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookings', verbose_name="Пользователь")
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name='bookings',
                                  verbose_name="Оборудование")
    start_date = models.DateField("Дата начала")
    end_date = models.DateField("Дата окончания")
    status = models.CharField("Статус брони", max_length=20, choices=STATUS_CHOICES, default='active')

    issue_condition = models.CharField("Состояние при выдаче", max_length=30, choices=CONDITION_CHOICES, default='good')
    return_condition = models.CharField("Состояние при возврате", max_length=30, choices=CONDITION_CHOICES, null=True,
                                        blank=True)

    created_at = models.DateTimeField("Время создания", auto_now_add=True)

    class Meta:
        verbose_name = "Бронирование"
        verbose_name_plural = "Бронирования"
        constraints = [
            ExclusionConstraint(
                name='prevent_overlapping_bookings',
                expressions=[
                    ('equipment', RangeOperators.EQUAL),
                    (DateRange('start_date', 'end_date', Func(value='[]', function='quote_literal')),
                     RangeOperators.OVERLAPS),
                ],
                condition=models.Q(status__in=['active', 'issued'])
            )
        ]

    def clean(self):
        profile = getattr(self.user, 'profile', None)
        if profile and profile.is_blocked:
            raise ValidationError("Ваш профиль заблокирован. Вы не можете бронировать оборудование.")

        max_days = 14 if (profile and profile.role == 'teacher') else 3
        if (self.end_date - self.start_date).days > max_days:
            raise ValidationError(f"Максимальный срок бронирования для вашей роли: {max_days} дней.")

        if self.start_date > timezone.now().date() + timedelta(days=14):
            raise ValidationError("Бронирование возможно не более чем за 14 дней до даты использования.")

        active_user_bookings = Booking.objects.filter(
            user=self.user,
            status__in=['active', 'issued']
        ).exclude(pk=self.pk).count()

        if active_user_bookings >= 2:
            raise ValidationError(
                "На одного пользователя разрешено не более 2 активных единиц оборудования одновременного учета.")

    def __str__(self):
        return f"Бронь #{self.id}: {self.equipment.name} — {self.user.username} [{self.start_date} - {self.end_date}]"