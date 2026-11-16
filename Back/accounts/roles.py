"""
Единая политика прав для пользователей системы (app.users).
Роли: строго 'user' и 'admin'.
"""
from django.contrib.auth.models import Group, Permission
from django.db.models import Q

ADMIN_GROUP = 'Администраторы оборудования'
APP_ROLES = {'admin', 'user'}


def application_role(roles):
    """
    Определяет роль в системе на основе ролей Keycloak.
    Если у пользователя есть роль 'admin' -> 'admin',
    если 'user' -> 'user', иначе None (отказ во входе).
    """
    if not roles:
        return None
    return next((role for role in ('admin', 'user') if role in roles), None)


def admin_group():
    group, _ = Group.objects.get_or_create(name=ADMIN_GROUP)
    allowed = Q(content_type__app_label='equipment', content_type__model__in=['category', 'equipment'])
    allowed |= Q(content_type__app_label='equipment', content_type__model='equipmentrequest',
                 codename__in=['view_equipmentrequest', 'change_equipmentrequest'])
    allowed |= Q(content_type__app_label='bookings', codename='view_booking')
    allowed |= Q(content_type__app_label='accounts', codename__in=['view_user', 'view_userprofile', 'change_userprofile'])
    group.permissions.set(Permission.objects.filter(allowed))
    return group


def apply_role(user, role):
    """
    Применяет роль к пользователю app.users.
    """
    clean_role = role if role in APP_ROLES else 'user'
    if user.role != clean_role:
        user.role = clean_role
        user.save(update_fields=['role'])
