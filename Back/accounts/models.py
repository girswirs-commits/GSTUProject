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

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Email адрес обязателен для создания пользователя.')
        email = email.strip().lower()
        extra_fields.pop('username', None)
        extra_fields.pop('password', None)
        first_name = extra_fields.pop('first_name', None)
        last_name = extra_fields.pop('last_name', None)
        extra_fields.setdefault('role', 'user')
        user = self.model(email=email, **extra_fields)
        if first_name:
            user.first_name = first_name
        if last_name:
            user.last_name = last_name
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

    def __init__(self, *args, **kwargs):
        first_name = kwargs.pop('first_name', None)
        last_name = kwargs.pop('last_name', None)
        kwargs.pop('username', None)
        kwargs.pop('password', None)
        super().__init__(*args, **kwargs)
        if first_name is not None:
            self.first_name = first_name
        if last_name is not None:
            self.last_name = last_name

    def __str__(self):
        role_label = 'Админ' if self.role == 'admin' else 'Пользователь'
        return f"{self.email} [{role_label}]"

    @property
    def password(self):
        return ''

    @password.setter
    def password(self, value):
        pass

    @property
    def first_name(self):
        return getattr(self, '_first_name', '')

    @first_name.setter
    def first_name(self, value):
        self._first_name = value

    @property
    def last_name(self):
        return getattr(self, '_last_name', '')

    @last_name.setter
    def last_name(self, value):
        self._last_name = value

    def get_full_name(self):
        full = f"{self.first_name} {self.last_name}".strip()
        return full if full else self.email

    def get_short_name(self):
        return self.first_name or self.email

    def save(self, *args, **kwargs):
        if 'update_fields' in kwargs and kwargs['update_fields'] is not None:
            valid_fields = {f.name for f in self._meta.fields}
            kwargs['update_fields'] = [f for f in kwargs['update_fields'] if f in valid_fields]
            if not kwargs['update_fields']:
                return
        super().save(*args, **kwargs)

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
        return False

    @is_superuser.setter
    def is_superuser(self, value):
        pass

    def get_username(self):
        return self.email

    def natural_key(self):
        return (self.email,)

    def has_perm(self, perm, obj=None):
        if self.role != 'admin':
            return False
        # Права на каталог, заявки и профили. Управление Django users/groups не передаётся.
        if perm in ('accounts.change_user', 'auth.change_group', 'auth.add_group', 'auth.delete_group'):
            return False
        return True

    def has_perms(self, perm_list, obj=None):
        return all(self.has_perm(perm, obj) for perm in perm_list)

    def has_module_perms(self, app_label):
        if self.role != 'admin':
            return False
        if app_label in ('auth',):
            return False
        return True

    @property
    def groups(self):
        class _UserGroups:
            def __init__(self, user):
                self.user = user
            def all(self):
                from django.contrib.auth.models import Group
                if self.user.role == 'admin':
                    return Group.objects.filter(name='Администраторы оборудования')
                return Group.objects.none()
            def filter(self, *args, **kwargs):
                return self.all().filter(*args, **kwargs)
            def exists(self):
                return self.all().exists()
            def set(self, groups):
                pass
            def clear(self):
                pass
        return _UserGroups(self)

    @property
    def user_permissions(self):
        class _UserPerms:
            def clear(self):
                pass
        return _UserPerms()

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
        class _ProfileProxy:
            def __init__(self, user):
                self._user = user

            @property
            def keycloak_id(self):
                if not self._user.keycloak_id:
                    return None
                from uuid import UUID
                try:
                    return UUID(str(self._user.keycloak_id))
                except (ValueError, TypeError):
                    return self._user.keycloak_id

            @keycloak_id.setter
            def keycloak_id(self, value):
                self._user.keycloak_id = str(value) if value else None

            @property
            def pk(self):
                return self._user.pk

            @property
            def id(self):
                return self._user.id

            @property
            def is_admin(self):
                return self._user.role == 'admin'

            @property
            def can_book(self):
                return not self._user.is_blocked

            @property
            def block_reason(self):
                return self._user.blocked_reason

            def save(self, *args, **kwargs):
                return self._user.save(*args, **kwargs)

            def refresh_from_db(self, *args, **kwargs):
                return self._user.refresh_from_db(*args, **kwargs)

            def __getattr__(self, name):
                return getattr(self._user, name)

            def __setattr__(self, name, value):
                if name in ('_user', 'keycloak_id'):
                    super().__setattr__(name, value)
                else:
                    setattr(self._user, name, value)

        return _ProfileProxy(self)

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
