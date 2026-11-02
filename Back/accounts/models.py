from django.db import models
from django.contrib.auth.models import User

# Делаем email в стандартной модели User уникальным
User._meta.get_field('email')._unique = True
User._meta.get_field('email').blank = False


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('user', 'Пользователь'),
        ('admin', 'Администратор'),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    group_name = models.CharField("Название группы", max_length=50, null=True, blank=True)
    role = models.CharField("Роль", max_length=15, choices=ROLE_CHOICES, default='user')
    is_blocked = models.BooleanField("Заблокирован", default=False)
    block_reason = models.TextField("Причина блокировки", blank=True, null=True)

    def __str__(self):
        role_display = self.get_role_display()
        user_id = self.user.email or self.user.username
        details = f", {self.group_name}" if self.group_name else ""
        return f"{user_id} ({role_display}{details})"

    class Meta:
        verbose_name = "Профиль пользователя"
        verbose_name_plural = "Профили пользователей"