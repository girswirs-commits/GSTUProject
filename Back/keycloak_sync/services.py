"""
Сервисные функции для синхронизации пользователей с Keycloak.
Этот файл отвечает за создание, обновление учетных записей и назначение ролей (admin/user)
в Keycloak, когда мы импортируем пользователей из CSV или вручную.
"""

import logging
from keycloak.exceptions import KeycloakError
from .client import get_keycloak_admin
from .exceptions import KeycloakUserOperationError, KeycloakSyncError

logger = logging.getLogger(__name__)


def assign_role(keycloak_admin, user_id, role_name):
    """
    Назначает пользователю роль уровня всего реалма ('admin' или 'user')
    и аккуратно снимает противоположную, чтобы не было путаницы.
    """
    try:
        # Находим нужную роль в Keycloak
        role_obj = keycloak_admin.get_realm_role(role_name)
        # Навешиваем эту роль на пользователя
        keycloak_admin.assign_realm_roles(user_id=user_id, roles=[role_obj])

        # Определяем противоположную роль (если ставим admin, то снимаем user, и наоборот)
        opposite_role_name = 'user' if role_name == 'admin' else 'admin'
        try:
            opposite_role_obj = keycloak_admin.get_realm_role(opposite_role_name)
            keycloak_admin.delete_realm_roles_of_user(user_id=user_id, roles=[opposite_role_obj])
        except KeycloakError:
            # Если противоположной роли у него и так не было — это нормальная ситуация, идем дальше
            pass

    except KeycloakError as exc:
        raise KeycloakUserOperationError(f"Ошибка назначения роли '{role_name}': {exc}") from exc


def upsert_user(keycloak_admin, email, first_name, last_name, role, password=None):
    """
    Создает пользователя в Keycloak или обновляет его данные, если он уже существует:
    1. Ищет пользователя по email.
    2. Если нашел — обновляет имя, фамилию и (если передан) новый пароль.
    3. Если не нашел — создает новую учетку с логином=email.
    4. Присваивает роль (admin или user) и возвращает уникальный UUID из Keycloak.
    """
    try:
        # Ищем пользователя в Keycloak по точному совпадению email
        users = keycloak_admin.get_users({'email': email, 'exact': True})
    except KeycloakError as exc:
        raise KeycloakUserOperationError(f"Ошибка поиска пользователя {email}: {exc}") from exc

    if users:
        # Пользователь уже есть — обновляем информацию о нем
        user_id = users[0]['id']
        payload = {
            'firstName': first_name,
            'lastName': last_name,
            'email': email,
            'enabled': True,
        }
        try:
            keycloak_admin.update_user(user_id=user_id, payload=payload)
            # Если в файле был указан пароль, обновляем его
            if password:
                keycloak_admin.set_user_password(user_id=user_id, password=password, temporary=False)
            logger.info(f"Keycloak: обновлен пользователь {email} (ID: {user_id})")
        except KeycloakError as exc:
            raise KeycloakUserOperationError(f"Ошибка обновления пользователя {email}: {exc}") from exc
    else:
        # Пользователя еще нет — создаем с нуля
        payload = {
            'username': email,
            'email': email,
            'firstName': first_name,
            'lastName': last_name,
            'enabled': True,
            'emailVerified': True,
        }
        try:
            # Создаем запись в Keycloak и получаем ее ID
            user_id = keycloak_admin.create_user(payload=payload)
            # Задаем пароль, если он передан
            if password:
                keycloak_admin.set_user_password(user_id=user_id, password=password, temporary=False)
            logger.info(f"Keycloak: создан пользователь {email} (ID: {user_id})")
        except KeycloakError as exc:
            raise KeycloakUserOperationError(f"Ошибка создания пользователя {email}: {exc}") from exc

    # Назначаем права доступа (роль admin или user)
    assign_role(keycloak_admin, user_id, role)

    return user_id


def sync_row_to_keycloak(email, first_name, last_name, role, password=None):
    """
    Удобная функция-помощник: сама берет подключение к Keycloak
    и вызывает создание/обновление пользователя.
    """
    keycloak_admin = get_keycloak_admin()
    return upsert_user(keycloak_admin, email, first_name, last_name, role, password)
