"""
Модель бронирования оборудования (Booking).
Это один из ключевых модулей системы: здесь прописаны строгие правила ТЗ
(лимит 2 прибора, максимум 3 дня для студентов, запрет для заблокированных)
и главное — железная защита от одновременного бронирования на уровне PostgreSQL (ExclusionConstraint).
"""

from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import RangeOperators
from django.db.models import F, Func, Value, Q
from equipment.models import Equipment


class Booking(models.Model):
    """
    Запись о бронировании прибора пользователем на определенные даты.
    """
    STATUS_CHOICES = [
        ('active', 'Активно (ожидает получения)'),
        ('issued', 'Выдано на руки'),
        ('returned', 'Возвращено'),
        ('cancelled', 'Отменено'),
        ('expired', 'Просрочено (неявка)'),
    ]

    # Кто забронировал
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bookings',
        verbose_name='Пользователь'
    )
    # Какой прибор
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.CASCADE,
        related_name='bookings',
        verbose_name='Оборудование'
    )
    # С какого по какое число
    start_date = models.DateField('Дата начала бронирования')
    end_date = models.DateField('Дата окончания бронирования')
    # Текущий статус брони
    status = models.CharField(
        'Статус брони',
        max_length=20,
        choices=STATUS_CHOICES,
        default='active',
        db_index=True
    )
    created_at = models.DateTimeField('Дата и время оформления', auto_now_add=True)

    class Meta:
        verbose_name = 'Бронирование'
        verbose_name_plural = 'Бронирования'
        ordering = ['-created_at']

        # ------------------------------------------------------------------
        # FR-BOOK-1: Защита от двойного бронирования на уровне базы данных
        # ------------------------------------------------------------------
        # Ограничение ExclusionConstraint через расширение btree_gist:
        # база данных сама физически отвергнет запись, если для одного и того же
        # оборудования диапазоны дат пересекутся среди записей со статусами 'active' или 'issued'.
        constraints = [
            ExclusionConstraint(
                name='exclude_overlapping_equipment_bookings',
                expressions=[
                    (F('equipment'), RangeOperators.EQUAL),
                    (Func(F('start_date'), F('end_date'), Value('[]'), function='daterange'), RangeOperators.OVERLAPS),
                ],
                condition=Q(status__in=['active', 'issued']),
            )
        ]

    def __str__(self):
        return f"Бронь #{self.id}: {self.equipment.name} ({self.user.email}) [{self.start_date} - {self.end_date}]"

    def clean(self):
        """
        Бизнес-правила валидации перед сохранением бронирования.
        Здесь проверяются все требования ТЗ с понятными сообщениями об ошибках для пользователя.
        """
        super().clean()

        if not self.equipment_id or not self.user_id or not self.start_date or not self.end_date:
            return

        # 1. FR-BOOK-2: Заблокированный студент не может брать приборы
        profile = getattr(self.user, 'profile', None)
        if profile and profile.is_blocked:
            reason = f": {profile.block_reason}" if profile.block_reason else ""
            raise ValidationError(
                f"Пользователь заблокирован{reason}. Создание новых бронирований запрещено."
            )

        # 2. Проверяем, что оборудование вообще исправно и не списано
        if not self.equipment.is_available and not self.pk:
            raise ValidationError({
                'equipment': f"Оборудование '{self.equipment.name}' в данный момент недоступно (статус: {self.equipment.get_status_display()})."
            })

        today = timezone.now().date()

        # 3. FR-BOOK-4: Нельзя бронировать задним числом
        if not self.pk and self.start_date < today:
            raise ValidationError({'start_date': 'Дата начала не может быть в прошлом.'})

        # 4. FR-BOOK-4: Дата окончания должна быть не раньше даты начала
        if self.end_date < self.start_date:
            raise ValidationError({'end_date': 'Дата окончания не может быть раньше даты начала.'})

        # 5. FR-BOOK-4: Ограничение срока аренды
        # Студенту можно максимум на 3 дня, лаборанту/админу — до 14 дней
        is_admin = (profile.role == 'admin') if profile else self.user.is_staff
        booking_days = (self.end_date - self.start_date).days + 1
        is_teacher = profile and profile.role == 'teacher'
        max_allowed_days = 14 if is_admin or is_teacher else 3

        if booking_days > max_allowed_days:
            user_type = 'сотрудников' if is_admin or is_teacher else 'студентов'
            raise ValidationError({
                'end_date': f"Максимальный срок бронирования для {user_type} составляет {max_allowed_days} календарных дня (выбрано: {booking_days} дн.)."
            })

        # 6. FR-BOOK-3: Студент не может набрать больше 2 приборов одновременно
        if not is_admin and self.status in ['active', 'issued']:
            active_qs = Booking.objects.filter(
                user=self.user,
                status__in=['active', 'issued']
            )
            # Исключаем текущую запись, если она уже редактируется
            if self.pk:
                active_qs = active_qs.exclude(pk=self.pk)

            if active_qs.count() >= 2:
                raise ValidationError(
                    "Превышен лимит одновременных бронирований: пользователь не может иметь более 2 активных или выданных броней."
                )

        # 7. FR-BOOK-1: Проверка наложения дат на уровне приложения,
        # чтобы показать понятную подсказку в веб-форме до того, как сработает ограничение СУБД
        if self.status in ['active', 'issued']:
            overlap_qs = Booking.objects.filter(
                equipment=self.equipment,
                status__in=['active', 'issued'],
                start_date__lte=self.end_date,
                end_date__gte=self.start_date
            )
            if self.pk:
                overlap_qs = overlap_qs.exclude(pk=self.pk)

            if overlap_qs.exists():
                conflict = overlap_qs.first()
                raise ValidationError(
                    f"Оборудование '{self.equipment.name}' уже забронировано на этот период (занято с {conflict.start_date} по {conflict.end_date})."
                )

    def save(self, *args, **kwargs):
        # Всегда вызываем полную валидацию перед записью в базу
        self.full_clean()
        super().save(*args, **kwargs)
