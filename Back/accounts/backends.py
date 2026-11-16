"""
Проверка OIDC токенов и аутентификация через Keycloak для модели app.users.
"""

import logging
from uuid import UUID

from django.core.exceptions import SuspiciousOperation
from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from mozilla_django_oidc.auth import OIDCAuthenticationBackend
from django.conf import settings
from .roles import application_role, apply_role

logger = logging.getLogger(__name__)
User = get_user_model()


class KeycloakOIDCAuthenticationBackend(OIDCAuthenticationBackend):
    """
    Обработчик входа через Keycloak 26.x.
    Связывает входящие OIDC токены с пользователями app.users по UUID и email.
    """

    def _verify_jws(self, token, key):
        import jwt
        try:
            if jwt.get_unverified_header(token).get('alg') != 'RS256':
                raise SuspiciousOperation('Недопустимый алгоритм ID token.')
            claims = jwt.decode(
                token, key, algorithms=['RS256'],
                issuer=settings.OIDC_OP_ISSUER,
                audience=self.OIDC_RP_CLIENT_ID,
                options={'require': ['iss', 'aud', 'exp', 'iat', 'sub', 'nonce']},
            )
            UUID(claims['sub'])
            audiences = claims['aud']
            if (isinstance(audiences, list) and len(audiences) > 1) or 'azp' in claims:
                if claims.get('azp') != self.OIDC_RP_CLIENT_ID:
                    raise SuspiciousOperation('Недопустимый authorized party ID token.')
            return claims
        except (jwt.PyJWTError, ValueError, TypeError, AttributeError) as exc:
            raise SuspiciousOperation('ID token не прошёл проверку.') from exc

    def get_payload_data(self, token, key):
        return self._verify_jws(token, key)

    def verify_token(self, token, **kwargs):
        nonce = kwargs.get('nonce')
        if not isinstance(nonce, str) or not nonce:
            raise SuspiciousOperation('Для ID token нужен nonce из OIDC-сессии.')
        import jwt
        try:
            header = jwt.get_unverified_header(token)
            if header.get('alg') != 'RS256':
                raise SuspiciousOperation('Недопустимый алгоритм ID token.')
            if self.OIDC_RP_IDP_SIGN_KEY is None and not header.get('kid'):
                raise SuspiciousOperation('В ID token отсутствует kid.')
            claims = super().verify_token(token, **kwargs)
            self._verified_exp = claims['exp']
            return claims
        except jwt.PyJWTError as exc:
            raise SuspiciousOperation('Некорректный ID token.') from exc

    def store_tokens(self, access_token, id_token):
        super().store_tokens(access_token, id_token)
        self.request.session['oidc_id_token'] = id_token
        self.request.session['oidc_verified_exp'] = self._verified_exp
        self.request.session.modified = True

    def get_userinfo(self, access_token, id_token, payload):
        userinfo = super().get_userinfo(access_token, id_token, payload)
        if not isinstance(userinfo, dict) or userinfo.get('sub') != payload.get('sub'):
            raise SuspiciousOperation('sub userinfo не совпадает с ID token.')
        claims = dict(payload)
        for name in ('email', 'given_name', 'family_name', 'group_name'):
            if name in userinfo:
                claims[name] = userinfo[name]
        return claims

    def verify_claims(self, claims):
        from django.core.validators import validate_email
        from django.core.exceptions import ValidationError
        try:
            UUID(claims['sub'])
            validate_email(claims['email'])
            for name, limit in (('email', 254), ('given_name', 150), ('family_name', 150), ('group_name', 50)):
                value = claims.get(name, '')
                if not isinstance(value, str) or len(value) > limit:
                    return False
        except (KeyError, TypeError, ValueError, AttributeError, ValidationError):
            return False
        return True

    def get_user(self, user_id):
        try:
            user = self.UserModel.objects.get(pk=user_id)
            return user if user and not user.is_blocked else user
        except self.UserModel.DoesNotExist:
            return None

    def filter_users_by_claims(self, claims):
        try:
            subject = str(UUID(claims['sub']))
        except (KeyError, ValueError, TypeError, AttributeError):
            raise SuspiciousOperation('В OIDC claims отсутствует корректный UUID sub.')

        # 1. Поиск строго по keycloak_id (UUID)
        qs = self.UserModel.objects.filter(keycloak_id=subject)
        if qs.exists():
            return qs

        return self.UserModel.objects.none()

    def _extract_roles(self, claims):
        roles = []
        if 'roles' in claims:
            if isinstance(claims['roles'], list):
                roles.extend(claims['roles'])
            elif isinstance(claims['roles'], str):
                roles.append(claims['roles'])

        realm_access = claims.get('realm_access', {})
        if isinstance(realm_access, dict):
            realm_roles = realm_access.get('roles', [])
            if isinstance(realm_roles, list):
                roles.extend(realm_roles)

        resource_access = claims.get('resource_access', {})
        if isinstance(resource_access, dict):
            client_access = resource_access.get(settings.OIDC_RP_CLIENT_ID, {})
            if isinstance(client_access, dict):
                client_roles = client_access.get('roles', [])
                if isinstance(client_roles, list):
                    roles.extend(client_roles)

        return {role for role in roles if isinstance(role, str)}

    @transaction.atomic
    def _sync_user_data(self, user, claims):
        subject = str(UUID(claims['sub']))
        if str(user.keycloak_id) != subject:
            raise SuspiciousOperation('UUID не совпадает с привязкой пользователя.')

        email = claims.get('email', '').strip().lower()
        if not email or self.UserModel.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
            raise SuspiciousOperation('Email недоступен для этого UUID.')

        if email and user.email != email:
            user.email = email
            user.save(update_fields=['email'])

        if user.keycloak_id != subject:
            user.keycloak_id = subject
            user.save(update_fields=['keycloak_id'])

        user.first_name = claims.get('given_name', '')
        user.last_name = claims.get('family_name', '')
        user.save(update_fields=['first_name', 'last_name'])
        roles = self._extract_roles(claims)
        role = application_role(roles)
        apply_role(user, role)

        group_name = claims.get('group_name') or claims.get('group') or claims.get('department')
        if group_name and user.group_name != group_name:
            user.group_name = group_name
            user.save(update_fields=['group_name'])

    def create_user(self, claims):
        subject_raw = claims['sub']
        subject = str(UUID(subject_raw))
        email = claims.get('email', '').strip().lower()
        if not email or self.UserModel.objects.filter(email__iexact=email).exists():
            return None

        roles = self._extract_roles(claims)
        role = application_role(roles)
        if not role:
            return None
        group_name = claims.get('group_name') or claims.get('group') or claims.get('department')

        user = self.UserModel.objects.create(
            id=UUID(subject),
            email=email,
            keycloak_id=subject,
            role=role,
            group_name=group_name, first_name=claims.get('given_name', ''), last_name=claims.get('family_name', '')
        )
        logger.info(f"Создан новый пользователь из Keycloak: {user.email} [{user.role}]")
        return user

    def update_user(self, user, claims):
        try:
            self._sync_user_data(user, claims)
        except IntegrityError as exc:
            raise SuspiciousOperation('Конфликт данных при обновлении пользователя.') from exc
        logger.info(f"Обновлены данные пользователя из Keycloak: {user.email}")
        return user if application_role(self._extract_roles(claims)) else None
