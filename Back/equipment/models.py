"""
Модели каталога оборудования кафедры и заявок на технику.
Здесь хранятся:
1. Category - категории (микроконтроллеры, осциллографы, датчики).
2. Equipment - конкретные физические приборы с инвентарными номерами.
3. EquipmentRequest - заявки студентов и преподавателей на закупку или починку.
"""

from django.db import models
from django.conf import settings
from django.utils.text import slugify


class Category(models.Model):
    """
    Категория оборудования (например: 'Микроконтроллеры', 'Сетевое оборудование').
    """
    name = models.CharField('Название категории', max_length=100)
    # slug нужен для красивых и понятных ссылок в браузере (например: /equipment/?category=microcontrollers)
    slug = models.SlugField('Символьный идентификатор (slug)', max_length=100, unique=True)

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Если slug забыли заполнить, генерируем его автоматически из названия
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Equipment(models.Model):
    """
    Конкретная единица техники в лаборатории.
    У каждой есть уникальный инвентарный номер с наклейки на корпусе.
    """
    STATUS_CHOICES = [
        ('available', 'Доступно'),
        ('maintenance', 'На обслуживании / ремонте'),
        ('written_off', 'Списано'),
    ]

    name = models.CharField('Наименование оборудования', max_length=200)
    # Инвентарный номер обязательно уникальный, по нему лаборант находит прибор
    inventory_number = models.CharField('Инвентарный номер', max_length=50, unique=True, db_index=True)
    # Привязка к категории (защищаем от случайного удаления категории, если в ней есть приборы)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='equipment',
        verbose_name='Категория'
    )
    description = models.TextField('Технические характеристики и комплектация', blank=True)
    # Текущее состояние: можно ли брать прямо сейчас или прибор сломан/списан
    status = models.CharField(
        'Состояние единицы',
        max_length=20,
        choices=STATUS_CHOICES,
        default='available'
    )
    # Флаг видимости в каталоге (можно скрыть прибор, не удаляя из базы)
    is_active = models.BooleanField(
        'Доступно для отображения в каталоге',
        default=True
    )

    class Meta:
        verbose_name = 'Единица оборудования'
        verbose_name_plural = 'Оборудование'
        ordering = ['category', 'name']

    def __str__(self):
        return f"{self.name} [#{self.inventory_number}]"

    # Свойство-проверка: свободно ли оборудование для бронирования
    @property
    def is_available(self):
        return self.status == 'available' and self.is_active


class EquipmentRequest(models.Model):
    """
    Заявка от студента или сотрудника:
    - либо на покупку нового оборудования для лабораторной работы;
    - либо на ремонт прибора, если он сгорел или сломался.
    """
    TYPE_CHOICES = [
        ('purchase', 'Закупка нового'),
        ('repair', 'Ремонт существующего'),
    ]

    STATUS_CHOICES = [
        ('pending', 'На рассмотрении'),
        ('approved', 'Одобрено'),
        ('rejected', 'Отклонено'),
        ('completed', 'Выполнено'),
    ]

    # Автор заявки (кто просит закупку или сообщает о поломке)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='equipment_requests',
        verbose_name='Автор заявки'
    )
    request_type = models.CharField(
        'Тип заявки',
        max_length=20,
        choices=TYPE_CHOICES,
        default='purchase'
    )
    title = models.CharField('Наименование прибора или узла', max_length=200)
    description = models.TextField('Обоснование необходимости или описание поломки')
    status = models.CharField(
        'Статус заявки',
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )
    created_at = models.DateTimeField('Дата и время создания', auto_now_add=True)

    class Meta:
        verbose_name = 'Заявка на оборудование'
        verbose_name_plural = 'Заявки на оборудование'
        ordering = ['-created_at']

    def __str__(self):
        return f"Заявка #{self.id} ({self.get_request_type_display()}): {self.title}"
