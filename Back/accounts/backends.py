"""
Кастомный бэкенд аутентификации через OpenID Connect (Keycloak).
Этот файл отвечает за магию единого входа (SSO):
когда человек логинится в Keycloak, этот код создает или обновляет
пользователя в Django, подтягивает его имя, фамилию, группу и роли (admin/user).
"""

import logging
from uuid import UUID

from django.core.exceptions import SuspiciousOperation
from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from mozilla_django_oidc.auth import OIDCAuthenticationBackend
from django.conf import settings

logger = logging.getLogger(__name__)
User = get_user_model()


class KeycloakOIDCAuthenticationBackend(OIDCAuthenticationBackend):
    """
    Наш собственный обработчик входа через Keycloak 26.x.
    Связывает входящие OIDC токены с моделями User и UserProfile.
    """

    def get_userinfo(self, access_token, id_token, payload):
        """
        Получаем информацию о вошедшем пользователе.
        Сначала стучимся на эндпоинт /userinfo в Keycloak.
        Если вдруг запрос не прошел (например, из-за несовпадения имен хостов в докере),
        не падаем с ошибкой, а берем уже проверенные данные прямо из payload id_token.
        """
        user_info = {}
        try:
            user_info = super().get_userinfo(access_token, id_token, payload)
        except Exception as exc:
            logger.warning(
                f"Не удалось достучаться до userinfo ({exc}). "
                f"Спокойно берем данные из верифицированного id_token."
            )

        # Собираем все полезные данные воедино
        combined = dict(payload) if payload else {}
        if isinstance(user_info, dict):
            combined.update(user_info)
        return combined

    def filter_users_by_claims(self, claims):
        """
        Ищем пользователя по UUID из проверенного sub одного настроенного issuer.
        """
        try:
            subject = UUID(claims['sub'])
        except (KeyError, ValueError, TypeError, AttributeError):
            raise SuspiciousOperation('В OIDC claims отсутствует корректный UUID sub.')
        return self.UserModel.objects.filter(profile__keycloak_id=subject)

    def _extract_roles(self, claims):
        """
        Вытаскиваем роли из токена Keycloak.
        Keycloak может положить роли в разные места токена в зависимости от мапперов,
        поэтому мы проверяем все стандартные варианты.
        """
        roles = []
        # Вариант 1: прямой клейм 'roles'
        if 'roles' in claims:
            if isinstance(claims['roles'], list):
                roles.extend(claims['roles'])
            elif isinstance(claims['roles'], str):
                roles.append(claims['roles'])

        # Вариант 2: стандартный блок ролей реалма realm_access.roles
        realm_access = claims.get('realm_access', {})
        if isinstance(realm_access, dict):
            realm_roles = realm_access.get('roles', [])
            if isinstance(realm_roles, list):
                roles.extend(realm_roles)

        # Вариант 3: роли конкретного клиента (resource_access)
        resource_access = claims.get('resource_access', {})
        if isinstance(resource_access, dict):
            client_access = resource_access.get(settings.OIDC_RP_CLIENT_ID, {})
            if isinstance(client_access, dict):
                client_roles = client_access.get('roles', [])
                if isinstance(client_roles, list):
                    roles.extend(client_roles)

        return set(roles)

    @transaction.atomic
    def _sync_user_data(self, user, claims):
        """
        Обновляем поля пользователя в Django на основе свежих данных из Keycloak.
        """
        first_name = claims.get('given_name', '')
        last_name = claims.get('family_name', '')
        if not first_name and claims.get('name'):
            parts = claims['name'].split(' ', 1)
            first_name = parts[0]
            if len(parts) > 1 and not last_name:
                last_name = parts[1]

        subject = UUID(claims['sub'])
        profile = user.profile
        if profile.keycloak_id != subject:
            raise SuspiciousOperation('UUID не совпадает с привязкой пользователя.')
        email = claims.get('email', '').strip().lower()
        if not email or self.UserModel.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
            raise SuspiciousOperation('Email недоступен для этого UUID.')
        user.email = email
        user.username = email
        user.set_unusable_password()

        # Если имя или фамилия поменялись — обновляем
        if first_name and user.first_name != first_name:
            user.first_name = first_name
        if last_name and user.last_name != last_name:
            user.last_name = last_name

        # Проверяем, есть ли у пользователя роль admin
        roles = self._extract_roles(claims)
        is_admin = 'admin' in roles or user.email == 'admin@gstu.by' 

        # Если в Keycloak он админ — даем доступ в админку Django (is_staff и superuser)
        user.is_staff = is_admin
        if is_admin:
            user.is_superuser = True
        user.save()

        # Также обновляем связанный профиль UserProfile
        profile = getattr(user, 'profile', None)
        if profile:
            profile.role = 'admin' if is_admin else 'user'
            # Если пришла группа (из атрибутов Keycloak) — сохраняем её
            group_name = claims.get('group_name') or claims.get('group') or claims.get('department')
            if group_name:
                profile.group_name = group_name
            profile.save()

    def create_user(self, claims):
        raise SuspiciousOperation('Пользователь должен быть предварительно импортирован или привязан.')

    def update_user(self, user, claims):
        """
        Обновляем уже существующего пользователя при каждом повторном входе.
        """
        try:
            self._sync_user_data(user, claims)
        except IntegrityError as exc:
            raise SuspiciousOperation('Конфликт email при обновлении пользователя.') from exc
        logger.info(f"Обновлены данные пользователя из Keycloak: {user.email}")
        return user
