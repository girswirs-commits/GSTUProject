"""Синхронизация по UUID; занятый email без привязки требует ручной сверки."""
from uuid import UUID

from keycloak.exceptions import KeycloakError
from .exceptions import KeycloakSyncError


class IdentityConflict(KeycloakSyncError):
    pass


def provision_user(kc, user):
    profile = user.profile
    try:
        if profile.keycloak_id:
            try:
                remote = kc.get_user(str(profile.keycloak_id))
            except KeycloakError as exc:
                if exc.response_code == 404:
                    raise IdentityConflict('Сохранённый UUID отсутствует в Keycloak. Нужна ручная сверка.') from None
                raise
            if remote.get('id') != str(profile.keycloak_id):
                raise IdentityConflict('Keycloak вернул другой UUID.')
        else:
            matches = kc.get_users({'email': user.email, 'exact': True})
            if matches:
                raise IdentityConflict('Email занят в Keycloak. Сверьте UUID и роль, выполните bind_keycloak_user --apply и повторите задание.')
            # Пароль выдаётся отдельно. При неизвестном результате создания
            # повтор не присваивает найденную по email учётную запись.
            remote_id = kc.create_user({
                'username': user.email, 'email': user.email, 'enabled': user.is_active,
                'emailVerified': False, 'firstName': user.first_name, 'lastName': user.last_name,
                'requiredActions': ['UPDATE_PASSWORD'],
            })
            remote = kc.get_user(remote_id)
        subject = UUID(remote['id'])
        roles = {role['name'] for role in kc.get_realm_roles_of_user(str(subject))}
        if profile.role == 'user' and 'admin' in roles:
            raise IdentityConflict('CSV не изменяет учётную запись администратора Keycloak.')
        attributes = dict(remote.get('attributes') or {})
        attributes['group_name'] = [profile.group_name or '']
        kc.update_user(str(subject), {
            'username': user.email, 'email': user.email,
            'firstName': user.first_name, 'lastName': user.last_name, 'attributes': attributes,
        })
        kc.assign_realm_roles(str(subject), [kc.get_realm_role(profile.role)])
        profile.keycloak_id = subject
        profile.save(update_fields=['keycloak_id'])
    except KeycloakError as exc:
        # Не включаем response body, где могут быть секретные данные.
        if exc.response_code in (400, 403, 409):
            raise IdentityConflict(f'Keycloak отклонил операцию (HTTP {exc.response_code}). Нужна ручная сверка.') from None
        raise KeycloakSyncError('Keycloak временно недоступен. Операция будет повторена.') from None
    except (ValueError, KeyError, TypeError) as exc:
        raise IdentityConflict('Некорректный UUID или ответ Keycloak.') from exc
