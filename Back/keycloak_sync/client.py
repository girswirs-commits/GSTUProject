"""Служебный доступ только через client credentials в realm приложения."""
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from keycloak import KeycloakAdmin
from keycloak.exceptions import KeycloakError

from .exceptions import KeycloakConnectionError


def get_keycloak_admin():
    if not settings.KEYCLOAK_SERVICE_CLIENT_SECRET:
        raise ImproperlyConfigured('Задайте KEYCLOAK_SERVICE_CLIENT_SECRET для служебного клиента.')
    try:
        return KeycloakAdmin(
            server_url=settings.KEYCLOAK_INTERNAL_URL + '/',
            realm_name=settings.KEYCLOAK_REALM,
            user_realm_name=settings.KEYCLOAK_REALM,
            client_id=settings.KEYCLOAK_SERVICE_CLIENT_ID,
            client_secret_key=settings.KEYCLOAK_SERVICE_CLIENT_SECRET,
            grant_type='client_credentials',
            verify=settings.OIDC_VERIFY_SSL,
            timeout=settings.OIDC_TIMEOUT,
            max_retries=0,
        )
    except KeycloakError as exc:
        # HTTP body и токены не включаются ни в сообщения, ни в логи.
        raise KeycloakConnectionError('Служебный доступ к Keycloak недоступен.') from exc
