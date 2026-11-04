"""
Собственные классы ошибок для работы с Keycloak.
Они помогают нам понятно и точно понимать, что пошло не так:
пропала связь с сервером или возникла ошибка при создании/изменении пользователя.
"""


class KeycloakSyncError(Exception):
    """Общая базовая ошибка синхронизации с Keycloak, от которой наследуются остальные."""
    pass


class KeycloakConnectionError(KeycloakSyncError):
    """Случается, если Keycloak недоступен по сети или не отвечает."""
    pass


class KeycloakUserOperationError(KeycloakSyncError):
    """Случается, если не удалось создать пользователя в Keycloak, сменить пароль или назначить роль."""
    pass
