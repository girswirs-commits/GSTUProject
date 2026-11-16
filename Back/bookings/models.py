"""
Модель журнала бронирований и выдачи оборудования (app.loan_journal).
Полностью согласована со скриптами Liquibase (таблица app.loan_journal, btree_gist ExclusionConstraint).
"""

from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone


class LoanJournal(models.Model):
    """
    Журнал бронирования и фактических выдач оборудования и методичек (app.loan_journal).
    """
    STATUS_CHOICES = [
        ('reserved', 'Забронировано (ожидает получения)'),
        ('issued', 'Выдано на руки'),
        ('returned', 'Возвращено'),
        ('overdue', 'Просрочено'),
        ('cancelled', 'Отменено'),
    ]

    CONDITION_CHOICES = [
        ('ok', 'Исправно'),
        ('damaged_case', 'Поврежден корпус'),
        ('broken', 'Неисправно'),
        ('lost', 'Утеряно'),
    ]

    id = models.BigAutoField(primary_key=True)
    equipment = models.ForeignKey(
        'equipment.Equipment',
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name='loans',
        verbose_name='Штучное оборудование'
    )
    inventory_batch = models.ForeignKey(
        'equipment.InventoryBatch',
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name='loans',
        verbose_name='Партия методичек'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.RESTRICT,
        related_name='loans',
        verbose_name='Пользователь'
    )
    quantity = models.IntegerField('Количество', default=1)
    start_time = models.DateTimeField('Дата и время начала бронирования')
    due_time = models.DateTimeField('Срок возврата (вернуть до)')
    actual_issued_at = models.DateTimeField('Фактическое время выдачи', null=True, blank=True)
    returned_at = models.DateTimeField('Фактическое время возврата', null=True, blank=True)
    status = models.CharField(
        'Статус брони',
        max_length=20,
        choices=STATUS_CHOICES,
        default='reserved'
    )
    condition_on_issue = models.CharField(
        'Состояние при выдаче',
        max_length=20,
        choices=CONDITION_CHOICES,
        null=True,
        blank=True
    )
    condition_on_return = models.CharField(
        'Состояние при возврате',
        max_length=20,
        choices=CONDITION_CHOICES,
        null=True,
        blank=True
    )
    created_at = models.DateTimeField('Дата оформления', auto_now_add=True)

    class Meta:
        db_table = 'app"."loan_journal'
        managed = False
        verbose_name = 'Бронирование / Выдача'
        verbose_name_plural = 'Журнал броней и выдач'
        ordering = ['-created_at']

    def __str__(self):
        item_title = self.equipment.name if self.equipment else (self.inventory_batch.name if self.inventory_batch else 'Предмет')
        return f"Бронь #{self.id}: {item_title} ({self.user.email}) [{self.status}]"

    # Свойства совместимости
    @property
    def start_date(self):
        return timezone.localtime(self.start_time).date() if self.start_time else None

    @start_date.setter
    def start_date(self, value):
        from datetime import datetime, time
        from django.utils import timezone
        if value:
            dt = datetime.combine(value, time.min) if hasattr(value, 'year') and not hasattr(value, 'hour') else value
            self.start_time = timezone.make_aware(dt) if timezone.is_naive(dt) else dt

    @property
    def end_date(self):
        return timezone.localtime(self.due_time).date() if self.due_time else None

    @end_date.setter
    def end_date(self, value):
        from datetime import datetime, time
        from django.utils import timezone
        if value:
            dt = datetime.combine(value, time.max.replace(microsecond=0)) if hasattr(value, 'year') and not hasattr(value, 'hour') else value
            self.due_time = timezone.make_aware(dt) if timezone.is_naive(dt) else dt

    def clean(self):
        """
        Бизнес-правила валидации перед сохранением бронирования.
        """
        super().clean()

        if not self.user_id or not self.start_time or not self.due_time:
            return

        # 1. Запрет бронирования заблокированным пользователям
        if not self.pk and self.user.is_blocked:
            reason = f": {self.user.blocked_reason}" if self.user.blocked_reason else ""
            raise ValidationError(
                f"Пользователь заблокирован{reason}. Создание новых бронирований запрещено."
            )

        # 2. Ограничение: должно быть выбрано ровно одно: штучное оборудование или партия
        if not self.equipment_id and not self.inventory_batch_id:
            raise ValidationError("Необходимо указать оборудование или партию методичек.")
        if self.equipment_id and self.inventory_batch_id:
            raise ValidationError("Нельзя одновременно забронировать штучное оборудование и партию.")

        if self.quantity < 1 or (self.equipment_id and self.quantity != 1):
            raise ValidationError({'quantity': 'Для прибора количество равно 1, для партии - положительное целое.'})

        # 3. Дата окончания должна быть строго позже даты начала
        if self.due_time <= self.start_time:
            raise ValidationError({'due_time': 'Срок сдачи должен быть строго позже времени начала бронирования.'})

        # 4. Нельзя создавать бронь в прошлом (до сегодняшнего дня)
        now = timezone.now()
        if not self.pk and self.due_time <= now:
            raise ValidationError({'due_time': 'Срок возврата должен быть позже текущего времени.'})
        if not self.pk and self.start_date < timezone.localdate(now):
            raise ValidationError({'start_time': 'Дата начала не может быть в прошлом.'})

        # 5. Ограничение срока аренды:
        # Для пользователей - максимум 3 дня, для админов/лаборантов - до 14 дней
        is_admin = (self.user.role == 'admin')
        duration_days = (self.end_date - self.start_date).days + 1
        max_days = 14 if is_admin else 3
        if duration_days > max_days:
            user_type = 'администраторов' if is_admin else 'пользователей'
            raise ValidationError({
                'due_time': f"Максимальный срок бронирования для {user_type} составляет {max_days} дн. (выбрано: {duration_days} дн.)."
            })

        # 6. Лимит одновременных активных броней:
        # Студент не может иметь более 2 активных броней (reserved, issued, overdue)
        if not is_admin and self.status in ['reserved', 'issued']:
            active_qs = LoanJournal.objects.filter(
                user=self.user,
                status__in=['reserved', 'issued', 'overdue']
            )
            if self.pk:
                active_qs = active_qs.exclude(pk=self.pk)
            if active_qs.count() >= 2:
                raise ValidationError("Превышен лимит одновременных бронирований: разрешено максимум 2 активные брони.")

        # 7. Валидация штучного оборудования
        if self.equipment_id:
            if not self.equipment.is_bookable and not self.pk:
                raise ValidationError({
                    'equipment': f"Оборудование '{self.equipment.name}' в данный момент недоступно (статус: {self.equipment.get_status_display()}, состояние: {self.equipment.get_condition_display()})."
                })

            # Проверка наложений интервалов дат
            if self.status in ['reserved', 'issued']:
                overlap_qs = LoanJournal.objects.filter(
                    equipment=self.equipment,
                    status__in=['reserved', 'issued', 'overdue'],
                    start_time__lt=self.due_time,
                    due_time__gt=self.start_time
                )
                if self.pk:
                    overlap_qs = overlap_qs.exclude(pk=self.pk)

                if overlap_qs.exists():
                    conflict = overlap_qs.first()
                    raise ValidationError(
                        f"Оборудование '{self.equipment.name}' уже забронировано на этот интервал (занято с {conflict.start_time.strftime('%d.%m.%Y %H:%M')} по {conflict.due_time.strftime('%d.%m.%Y %H:%M')})."
                    )

        # 8. Валидация партии методичек
        if self.inventory_batch_id:
            if self.quantity < 1:
                raise ValidationError({'quantity': 'Количество должно быть не менее 1.'})
            if not self.pk and self.inventory_batch.available_quantity < self.quantity:
                raise ValidationError({
                    'quantity': f"Недостаточно экземпляров в наличии. Доступно: {self.inventory_batch.available_quantity} шт."
                })

    def save(self, *args, **kwargs):
        if not self.pk:
            self.full_clean()
        super().save(*args, **kwargs)


# Алиас для обратной совместимости
Booking = LoanJournal


class AuditEvent(models.Model):
    """Неизменяемый журнал бизнес-операций; схема управляется Liquibase."""
    id = models.BigAutoField(primary_key=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.RESTRICT, related_name='performed_events')
    loan = models.ForeignKey(LoanJournal, null=True, on_delete=models.RESTRICT, related_name='events')
    target_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.RESTRICT, related_name='audit_events')
    request = models.ForeignKey('equipment.EquipmentRequest', null=True, on_delete=models.RESTRICT, related_name='events')
    action = models.CharField(max_length=40)
    previous_status = models.CharField(max_length=20, null=True)
    new_status = models.CharField(max_length=20)
    created_at = models.DateTimeField(default=timezone.now)
    details = models.JSONField(default=dict)

    class Meta:
        managed = False
        db_table = 'app"."audit_events'
        ordering = ['id']
