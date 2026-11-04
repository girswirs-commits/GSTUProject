from django.apps import AppConfig


class KeycloakSyncConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'keycloak_sync'
    verbose_name = 'Синхронизация с Keycloak Admin API'
