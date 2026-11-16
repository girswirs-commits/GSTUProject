from uuid import uuid4
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import SuspiciousOperation
from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.backends import KeycloakOIDCAuthenticationBackend


class IdentityTests(TestCase):
    def setUp(self):
        self.backend = KeycloakOIDCAuthenticationBackend()
        self.subject = uuid4()
        self.user = get_user_model().objects.create_user(email='old@example.test')
        self.user.profile.keycloak_id = self.subject
        self.user.profile.save()

    def claims(self, **extra):
        return {'sub': str(self.subject), 'email': self.user.email, 'roles': ['user'], **extra}

    def test_uuid_is_unique_but_multiple_nulls_are_allowed(self):
        other = get_user_model().objects.create_user(email='other@example.test')
        with self.assertRaises(IntegrityError), transaction.atomic():
            other.profile.keycloak_id = self.subject
            other.profile.save()

    def test_new_subject_with_same_email_cannot_inherit_profile(self):
        claims = self.claims(sub=str(uuid4()))
        self.assertFalse(self.backend.filter_users_by_claims(claims).exists())
        with patch.object(self.backend, 'get_userinfo', return_value=claims):
            self.assertIsNone(self.backend.get_or_create_user('access', 'id', claims))
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.keycloak_id, self.subject)

    def test_changed_email_keeps_uuid_and_local_id(self):
        claims = self.claims(email='new@example.test')
        user = self.backend.filter_users_by_claims(claims).get()
        self.backend.update_user(user, claims)
        user.refresh_from_db()
        self.assertEqual(user.pk, self.user.pk)
        self.assertEqual(user.email, 'new@example.test')
        self.assertEqual(user.profile.keycloak_id, self.subject)
        self.assertFalse(user.has_usable_password())

    def test_email_conflict_does_not_change_either_account(self):
        get_user_model().objects.create_user(email='taken@example.test')
        with self.assertRaises(SuspiciousOperation):
            self.backend.update_user(self.user, self.claims(email='taken@example.test'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'old@example.test')

    def test_missing_or_invalid_subject_is_rejected(self):
        for value in ('', None, 'invalid'):
            with self.subTest(sub=value), self.assertRaises(SuspiciousOperation):
                self.backend.filter_users_by_claims(self.claims(sub=value))

    def test_unbound_email_is_not_adopted_by_oidc(self):
        user = get_user_model().objects.create_user(email='unbound@example.test')
        claims = self.claims(sub=str(uuid4()), email=user.email)
        self.assertFalse(self.backend.filter_users_by_claims(claims).exists())
        with self.assertRaises(SuspiciousOperation):
            self.backend.update_user(user, claims)
        self.assertIsNone(self.backend.create_user(claims))
        user.refresh_from_db()
        self.assertIsNone(user.keycloak_id)
