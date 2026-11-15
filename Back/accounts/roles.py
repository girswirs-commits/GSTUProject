"""
Единая политика прав для пользователей системы (app.users).
Роли: строго 'user' и 'admin'.
"""

APP_ROLES = {'admin', 'user'}


def application_role(roles):
    """
    Определяет роль в системе на основе ролей Keycloak.
    Если у пользователя есть роль 'admin' -> 'admin', иначе -> 'user'.
    """
    if not roles:
        return 'user'
    if 'admin' in roles:
        return 'admin'
    return 'user'


def apply_role(user, role):
    """
    Применяет роль к пользователю app.users.
    """
    clean_role = role if role in APP_ROLES else 'user'
    if user.role != clean_role:
        user.role = clean_role
        user.save(update_fields=['role'])
