"""Единая политика прав для связанных с Keycloak пользователей."""
from django.contrib.auth.models import Group, Permission
from django.db.models import Q

ADMIN_GROUP = 'Администраторы оборудования'
APP_ROLES = {'admin', 'student', 'teacher'}


def application_role(roles):
    return next((role for role in ('admin', 'teacher', 'student') if role in roles), None)


def admin_group():
    group, _ = Group.objects.get_or_create(name=ADMIN_GROUP)
    # Права на каталог, заявки и блокировки. Управление Django users/groups,
    # паролями, UUID и назначениями ролей не передаётся администратору учёта.
    allowed = Q(content_type__app_label='equipment', content_type__model__in=['category', 'equipment'])
    allowed |= Q(content_type__app_label='equipment', content_type__model='equipmentrequest',
                 codename__in=['view_equipmentrequest', 'change_equipmentrequest'])
    allowed |= Q(content_type__app_label='bookings', codename='view_booking')
    allowed |= Q(content_type__app_label='accounts', codename__in=['view_user', 'view_userprofile', 'change_userprofile'])
    group.permissions.set(Permission.objects.filter(allowed))
    return group


def apply_role(user, role):
    user.is_staff = role == 'admin'
    user.is_superuser = False
    if user.has_usable_password():
        user.set_unusable_password()
    user.save()
    user.groups.set([admin_group()] if role == 'admin' else [])
    user.user_permissions.clear()
    user.profile.role = role or 'student'
    user.profile.save(update_fields=['role'])
    for attr in ('_perm_cache', '_user_perm_cache', '_group_perm_cache'):
        user.__dict__.pop(attr, None)
