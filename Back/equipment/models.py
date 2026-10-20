from django.db import models

# Create your models here.

from django.db import models

class Category(models.Model):
    name = models.CharField("Название категории", max_length=100)
    description = models.TextField("Описание", blank=True)

    class Meta:
        verbose_name = "Категория оборудования"
        verbose_name_plural = "Категории оборудования"

    def __str__(self):
        return self.name

class Equipment(models.Model):
    STATUS_CHOICES = [
        ('available', 'Свободно'),
        ('issued', 'Выдано'),
        ('repair', 'На ремонте'),
        ('blacklisted', 'В чёрном списке'),
    ]

    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='items', verbose_name="Категория")
    name = models.CharField("Название оборудования", max_length=200)
    inventory_number = models.CharField("Инвентарный номер", max_length=50, unique=True, null=True, blank=True)
    is_manual = models.BooleanField("Методичка / Количественный учёт", default=False)
    total_quantity = models.PositiveIntegerField("Общее количество", default=1)
    available_quantity = models.PositiveIntegerField("Доступно штук", default=1)
    status = models.CharField("Статус", max_length=20, choices=STATUS_CHOICES, default='available')
    description = models.TextField("Описание", blank=True)

    class Meta:
        verbose_name = "Единица оборудования"
        verbose_name_plural = "Каталог оборудования"

    def __str__(self):
        if self.is_manual:
            return f"{self.name} (остаток: {self.available_quantity}/{self.total_quantity})"
        return f"{self.name} [{self.inventory_number or 'Без инв. №'}] - {self.get_status_display()}"


class EquipmentRequest(models.Model):
    """Форма запроса нового/недостающего оборудования от студентов"""
    PRIORITY_CHOICES = [
        ('lab', 'Для лабораторной работы'),
        ('diploma', 'Для дипломной работы'),
        ('coursework', 'Для курсового проекта'),
        ('other', 'Другое'),
    ]

    title = models.CharField("Название/Модель оборудования", max_length=250)
    quantity = models.PositiveIntegerField("Количество (шт.)", default=1)
    purpose = models.CharField("Цель / Приоритет", max_length=30, choices=PRIORITY_CHOICES)
    full_name = models.CharField("ФИО студента", max_length=150)
    group_name = models.CharField("Номер группы", max_length=30)
    created_at = models.DateTimeField("Дата подачи", auto_now_add=True)
    is_processed = models.BooleanField("Обработано лаборантом", default=False)

    class Meta:
        verbose_name = "Запрос нового оборудования"
        verbose_name_plural = "Запросы нового оборудования"

    def __str__(self):
        return f"{self.title} ({self.quantity} шт.) — {self.full_name} ({self.group_name})"