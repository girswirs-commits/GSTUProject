"""
Модели каталога оборудования, категорий, партий методичек и заявок.
Полностью согласованы со схемой app и скриптами Liquibase (таблицы app.categories,
app.equipments, app.inventory_batches, app.equipment_requests).
"""

from django.db import models
from django.conf import settings


class Category(models.Model):
    """
    Категория фонда оборудования или методичек (app.categories).
    """
    id = models.BigAutoField(primary_key=True)
    name = models.CharField('Название категории', max_length=255, unique=True)
    created_at = models.DateTimeField('Дата создания', auto_now_add=True)

    class Meta:
        db_table = 'app"."categories'
        managed = False
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def slug(self):
        return str(self.id)

    @slug.setter
    def slug(self, value):
        pass


class Equipment(models.Model):
    """
    Штучная единица оборудования с инвентарным/серийным номером (app.equipments).
    """
    STATUS_CHOICES = [
        ('available', 'Доступно'),
        ('reserved', 'Забронировано'),
        ('issued', 'Выдано на руки'),
        ('repair', 'В ремонте'),
        ('blacklist', 'Недоступно'),
    ]

    CONDITION_CHOICES = [
        ('ok', 'Исправно'),
        ('damaged_case', 'Поврежден корпус'),
        ('broken', 'Неисправно'),
        ('lost', 'Утеряно'),
    ]

    id = models.BigAutoField(primary_key=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.RESTRICT,
        related_name='equipments',
        verbose_name='Категория'
    )
    name = models.CharField('Наименование оборудования', max_length=255)
    serial_num = models.CharField('Серийный / Инвентарный номер', max_length=255, unique=True)
    status = models.CharField(
        'Статус',
        max_length=20,
        choices=STATUS_CHOICES,
        default='available'
    )
    condition = models.CharField(
        'Физическое состояние',
        max_length=20,
        choices=CONDITION_CHOICES,
        default='ok'
    )
    created_at = models.DateTimeField('Дата создания', auto_now_add=True)

    class Meta:
        db_table = 'app"."equipments'
        managed = False
        verbose_name = 'Единица оборудования'
        verbose_name_plural = 'Штучное оборудование'
        ordering = ['category', 'name']

    def __str__(self):
        return f"{self.name} [#{self.serial_num}]"

    @property
    def is_available(self):
        return self.is_bookable and self.occupancy == 'available'

    @property
    def is_bookable(self):
        return self.status not in ('repair', 'blacklist') and self.condition == 'ok'

    @property
    def technical_status(self):
        return self.status if self.status in ('repair', 'blacklist') else 'available'

    @property
    def occupancy(self):
        from django.utils import timezone
        loans = self.loans.all()
        if any(loan.status in ('issued', 'overdue') for loan in loans):
            return 'issued'
        now = timezone.now()
        if any(loan.status == 'reserved' and loan.start_time <= now < loan.due_time for loan in loans):
            return 'reserved'
        return 'available'

    # Совместимость с предыдущим полем inventory_number
    @property
    def inventory_number(self):
        return self.serial_num

    @inventory_number.setter
    def inventory_number(self, value):
        self.serial_num = value

    @property
    def description(self):
        return f"Инвентарный номер: {self.serial_num}. Состояние: {self.get_condition_display()}."

    @property
    def is_active(self):
        return self.status != 'blacklist'

    @property
    def status_badge_text(self):
        if self.condition == 'lost' or self.status == 'blacklist':
            return 'Недоступно'
        if self.status == 'repair' or self.condition == 'broken':
            return 'В ремонте'
        if self.status == 'reserved':
            return 'Забронировано'
        if self.status == 'issued':
            return 'Выдано на руки'
        if self.is_available:
            return 'Доступно'
        return 'Недоступно'

    @property
    def status_badge_class(self):
        if self.condition == 'lost' or self.status == 'blacklist':
            return 'badge-danger'
        if self.status == 'repair' or self.condition == 'broken':
            return 'badge-repair'
        if self.status == 'reserved':
            return 'badge-reserved'
        if self.status == 'issued':
            return 'badge-issued'
        if self.is_available:
            return 'badge-available'
        return 'badge-secondary'


class InventoryBatch(models.Model):
    """
    Партия методических пособий или расходных материалов без инвентарных номеров (app.inventory_batches).
    """
    id = models.BigAutoField(primary_key=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.RESTRICT,
        related_name='inventory_batches',
        verbose_name='Категория'
    )
    name = models.CharField('Название руководства / материала', max_length=255)
    total_quantity = models.IntegerField('Всего экземпляров', default=1)
    available_quantity = models.IntegerField('Доступно для выдачи', default=1)
    created_at = models.DateTimeField('Дата создания', auto_now_add=True)

    class Meta:
        db_table = 'app"."inventory_batches'
        managed = False
        verbose_name = 'Партия методичек / материалов'
        verbose_name_plural = 'Партии методичек'
        ordering = ['category', 'name']

    def __str__(self):
        return f"{self.name} (Доступно: {self.available_quantity}/{self.total_quantity})"


class EquipmentRequest(models.Model):
    """
    Заявка преподавателя/студента на ремонт оборудования или закупку нового (app.equipment_requests).
    """
    TYPE_CHOICES = [
        ('repair', 'Ремонт существующего'),
        ('new', 'Закупка нового'),
    ]

    STATUS_CHOICES = [
        ('pending', 'На рассмотрении'),
        ('approved', 'Одобрено'),
        ('in_progress', 'В процессе ремонта/закупки'),
        ('completed', 'Выполнено'),
        ('failed', 'Не выполнено'),
        ('rejected', 'Отклонено'),
    ]

    id = models.BigAutoField(primary_key=True)
    request_type = models.CharField(
        'Тип заявки',
        max_length=20,
        choices=TYPE_CHOICES
    )
    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name='requests',
        verbose_name='Оборудование для ремонта'
    )
    requested_item_name = models.CharField(
        'Наименование оборудования при закупке',
        max_length=255,
        null=True,
        blank=True
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.RESTRICT,
        related_name='equipment_requests',
        verbose_name='Автор заявки'
    )
    description = models.TextField('Описание поломки или обоснование закупки')
    status = models.CharField(
        'Статус заявки',
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )
    admin_comment = models.TextField('Комментарий администратора', null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        db_column='resolved_by',
        related_name='resolved_requests',
        verbose_name='Администратор, закрывший заявку'
    )
    created_at = models.DateTimeField('Дата создания', auto_now_add=True)
    resolved_at = models.DateTimeField('Дата решения', null=True, blank=True)

    class Meta:
        db_table = 'app"."equipment_requests'
        managed = False
        verbose_name = 'Заявка на оборудование'
        verbose_name_plural = 'Заявки на оборудование'
        ordering = ['-created_at']

    def __str__(self):
        title = self.equipment.name if self.equipment else (self.requested_item_name or 'Заявка')
        return f"Заявка #{self.id} ({self.get_request_type_display()}): {title}"

    @property
    def title(self):
        return self.equipment.name if self.equipment else (self.requested_item_name or '')

    def sync_equipment_status(self):
        """Вызывается сервисом под блокировкой прибора после перехода заявки."""
        if not self.equipment_id or self.request_type != 'repair':
            return
        eq = self.equipment
        if eq.condition == 'lost':
            return
        active = EquipmentRequest.objects.filter(equipment=eq, request_type='repair', status__in=['approved', 'in_progress']).exists()
        if self.status == 'failed':
            eq.status, eq.condition = 'blacklist', 'broken'
        elif active:
            eq.status, eq.condition = 'repair', 'broken'
        elif self.status == 'completed':
            eq.status, eq.condition = 'available', 'ok'
        else:
            return
        eq.save(update_fields=['status', 'condition'])
