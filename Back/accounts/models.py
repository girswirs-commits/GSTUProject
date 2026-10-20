from django.db import models

# Create your models here.

from django.db import models
from django.contrib.auth.models import User

class StudentProfile(models.Model):
    ROLE_CHOICES = [
        ('student', 'Студент'),
        ('teacher', 'Преподаватель'),
        ('admin', 'Администратор'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    student_ticket = models.CharField("Номер студенческого билета", max_length=30, unique=True, null=True, blank=True)
    group_name = models.CharField("Название группы", max_length=20, null=True, blank=True)
    role = models.CharField("Роль", max_length=15, choices=ROLE_CHOICES, default='student')
    is_blocked = models.BooleanField("Заблокирован", default=False)
    block_reason = models.TextField("Причина блокировки", blank=True, null=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.group_name or self.role})"

    class Meta:
        verbose_name = "Профиль пользователя"
        verbose_name_plural = "Профили пользователей"