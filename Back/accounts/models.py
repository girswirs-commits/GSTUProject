"""
Модель пользователя системы учета кафедры, согласованная с таблицей app.users Liquibase.
Первичный ключ: UUID (связка с Keycloak sub).
Роли: строго 'user' и 'admin'.
"""

import uuid
from django.db import models


class UserManager(models.Manager):
    """
    Менеджер пользователей: поиск и получение пользователя по email или keycloak_id.
    """
    def get_by_natural_key(self, email):
        return self.get(**{f"{self.model.USERNAME_FIELD}__iexact": email})

    def create_user(self, email, **extra_fields):
        if not email:
            raise ValueError('Email адрес обязателен для создания пользователя.')
        email = email.strip().lower()
        extra_fields.setdefault('role', 'user')
        user = self.model(email=email, **extra_fields)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, **extra_fields):
        extra_fields['role'] = 'admin'
        return self.create_user(email, **extra_fields)


class User(models.Model):
    """
    Пользователь системы (app.users).
    Таблица создается и версионируется исключительно через Liquibase.
    """
    ROLE_CHOICES = [
        ('user', 'Пользователь'),
        ('admin', 'Администратор'),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        verbose_name='UUID пользователя'
    )
    email = models.EmailField(
        max_length=255,
        unique=True,
        verbose_name='Корпоративная электронная почта'
    )
    keycloak_id = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        verbose_name='Идентификатор Keycloak sub'
    )
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='user',
        verbose_name='Роль в системе'
    )
    group_name = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        verbose_name='Учебная группа / кафедра'
    )
    is_blocked = models.BooleanField(
        default=False,
        verbose_name='Флаг блокировки'
    )
    blocked_reason = models.TextField(
        null=True,
        blank=True,
        verbose_name='Причина блокировки'
    )
    blocked_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Дата и время блокировки'
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания'
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Дата обновления'
    )

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        db_table = 'app"."users'
        managed = False
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'
        ordering = ['email']

    def __str__(self):
        role_label = 'Админ' if self.role == 'admin' else 'Пользователь'
        return f"{self.email} [{role_label}]"

    # Django Auth Protocol
    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    @property
    def is_active(self):
        return not self.is_blocked

    @property
    def is_staff(self):
        return self.role == 'admin'

    @property
    def is_superuser(self):
        return self.role == 'admin'

    def get_username(self):
        return self.email

    def natural_key(self):
        return (self.email,)

    def has_perm(self, perm, obj=None):
        return self.role == 'admin'

    def has_perms(self, perm_list, obj=None):
        return self.role == 'admin'

    def has_module_perms(self, app_label):
        return self.role == 'admin'

    def get_session_auth_hash(self):
        from django.utils.crypto import salted_hmac
        key_salt = "accounts.models.User.get_session_auth_hash"
        value = f"{self.id}:{self.keycloak_id or ''}:{self.role}"
        return salted_hmac(key_salt, value, algorithm="sha256").hexdigest()

    def get_session_auth_fallback_hash(self):
        return []

    def has_usable_password(self):
        return False

    def set_password(self, raw_password):
        pass

    def check_password(self, raw_password):
        return False

    def set_unusable_password(self):
        pass

    # Совместимость с кодом, обращающимся к user.profile.*
    @property
    def profile(self):
        return self

    @property
    def is_admin(self):
        return self.role == 'admin'

    @property
    def can_book(self):
        return not self.is_blocked

    @property
    def block_reason(self):
        return self.blocked_reason

    @property
    def bookings(self):
        return self.loans
