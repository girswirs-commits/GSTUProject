"""
Клиент для подключения к панели управления Keycloak (Admin REST API).
Этот модуль создает административное соединение с Keycloak под учеткой главного админа,
чтобы наш сайт мог автоматически создавать пользователей, менять им пароли и назначать роли.
"""

import logging
from django.conf import settings
from keycloak import KeycloakAdmin
from keycloak.exceptions import KeycloakError, KeycloakConnectionError as KCConnectionError
from .exceptions import KeycloakConnectionError

logger = logging.getLogger(__name__)


def get_keycloak_admin():
    """
    Создает и настраивает объект KeycloakAdmin.
    С его помощью Django ходит в Keycloak и управляет пользователями как администратор.
    """
    # Берем адрес Keycloak внутри docker-сети (обычно http://keycloak:8080)
    server_url = getattr(settings, 'KEYCLOAK_INTERNAL_URL', settings.KEYCLOAK_SERVER_URL)
    # Данные мастер-администратора из настроек / переменных окружения
    username = settings.KEYCLOAK_ADMIN_USER
    password = settings.KEYCLOAK_ADMIN_PASSWORD
    # Имя нашего реалма (gstu)
    realm_name = settings.KEYCLOAK_REALM

    try:
        # Авторизуемся в Keycloak под мастер-аккаунтом
        keycloak_admin = KeycloakAdmin(
            server_url=server_url,
            username=username,
            password=password,
            realm_name=realm_name,
            user_realm_name="master",
            verify=getattr(settings, 'OIDC_VERIFY_SSL', False),
            timeout=10,
        )
        return keycloak_admin
    except (KCConnectionError, KeycloakError, Exception) as exc:
        # Если Keycloak выключен или неверный пароль — пишем в лог и бросаем понятную ошибку
        logger.error(f"Не удалось подключиться к Keycloak Admin REST API: {exc}")
        raise KeycloakConnectionError(f"Ошибка подключения к Keycloak Admin API: {exc}") from exc
