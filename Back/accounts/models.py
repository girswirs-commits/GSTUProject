"""
Модели пользователей и их профилей.
Здесь мы делаем так, чтобы главным логином был email (как требует ТЗ),
а также создаем профиль с ролью (студент/админ), группой и статусом блокировки.
"""

from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.conf import settings


class CustomUserManager(BaseUserManager):
    """
    Менеджер пользователей: переопределяем создание юзеров,
    потому что у нас вход строго по email, а не по стандартному логину.
    """

    def create_user(self, email, password=None, **extra_fields):
        # Без почты пользователя создать нельзя
        if not email:
            raise ValueError('Email адрес обязателен для создания пользователя.')

        email = self.normalize_email(email)
        # Если username не передали отдельно, делаем его равным email
        username = extra_fields.pop('username', email)
        user = self.model(email=email, username=username, **extra_fields)

        # Если пароль есть — хешируем его, если нет — помечаем как аккаунт без пароля
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        # Создание суперпользователя для админки
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Суперпользователь должен иметь is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Суперпользователь должен иметь is_superuser=True.')

        user = self.create_user(email, password, **extra_fields)

        # Новому суперпользователю сразу ставим роль админа в профиле
        if hasattr(user, 'profile'):
            user.profile.role = 'admin'
            user.profile.save()
        return user


class User(AbstractUser):
    """
    Кастомная модель пользователя Django.
    Главное отличие от стандартной — email строго обязателен и уникален.
    """
    email = models.EmailField('Email адрес', unique=True, blank=False)

    objects = CustomUserManager()

    # Делаем email главным полем для авторизации
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def save(self, *args, **kwargs):
        # Следим, чтобы username всегда совпадал с email для совместимости
        if not self.username:
            self.username = self.email
        super().save(*args, **kwargs)

    def __str__(self):
        full_name = self.get_full_name()
        return f"{full_name} ({self.email})" if full_name else self.email


class UserProfile(models.Model):
    """
    Дополнительный профиль пользователя:
    здесь храним учебную группу, привязку к Keycloak UUID, роль и статус блокировки.
    """
    ROLE_CHOICES = [
        ('student', 'Студент'),
        ('teacher', 'Преподаватель'),
        ('admin', 'Администратор'),
    ]

    # Связываем профиль один-к-одному с аккаунтом пользователя
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='Пользователь'
    )
    # Идентификатор пользователя в Keycloak для быстрой синхронизации
    keycloak_id = models.UUIDField(
        'Идентификатор Keycloak',
        null=True,
        blank=True,
        unique=True
    )
    # Учебная группа студента (например, ИТ-31) или отдел сотрудника
    group_name = models.CharField(
        'Учебная группа / подразделение',
        max_length=50,
        blank=True,
        null=True
    )
    # Роль в системе: обычный пользователь (студент) или администратор (лаборант)
    role = models.CharField(
        'Роль в системе',
        max_length=10,
        choices=ROLE_CHOICES,
        default='student'
    )
    # Флаг блокировки: если True — бронировать оборудование нельзя
    is_blocked = models.BooleanField(
        'Заблокирован',
        default=False,
        help_text='Блокировка за нарушения правил бронирования и возврата оборудования'
    )
    # Текстовая причина, почему человека заблокировали (например, не сдал вовремя плату)
    block_reason = models.TextField(
        'Причина блокировки',
        blank=True,
        null=True
    )

    class Meta:
        verbose_name = 'Профиль пользователя'
        verbose_name_plural = 'Профили пользователей'

    def __str__(self):
        return f"Профиль: {self.user.email} [{self.get_role_display()}]"

    # Удобные свойства-помощники для использования в шаблонах и проверках
    @property
    def is_admin(self):
        return self.role == 'admin'

    @property
    def can_book(self):
        # Бронировать разрешено только если пользователь не в бане
        return not self.is_blocked
