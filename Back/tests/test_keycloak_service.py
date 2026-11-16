from io import StringIO
import secrets
from uuid import uuid4
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from keycloak_sync.client import get_keycloak_admin


class ServiceClientTests(TestCase):
    @override_settings(KEYCLOAK_SERVICE_CLIENT_SECRET=secrets.token_urlsafe(32))
    def test_client_uses_realm_client_credentials_without_master_password(self):
        with patch('keycloak_sync.client.KeycloakAdmin') as admin:
            get_keycloak_admin()
        kwargs = admin.call_args.kwargs
        self.assertEqual(kwargs['grant_type'], 'client_credentials')
        self.assertEqual(kwargs['realm_name'], 'gstu')
        self.assertEqual(kwargs['user_realm_name'], 'gstu')
        self.assertEqual(kwargs['client_id'], 'gstu-provisioner')
        self.assertNotIn('username', kwargs)
        self.assertNotIn('password', kwargs)
        self.assertTrue(kwargs['verify'])

    @override_settings(KEYCLOAK_SERVICE_CLIENT_SECRET='')
    def test_empty_service_secret_is_rejected(self):
        with self.assertRaises(ImproperlyConfigured):
            get_keycloak_admin()


class BindIdentityTests(TestCase):
    def setUp(self):
        self.subject = uuid4()
        self.remote = {'id': str(self.subject), 'email': 'bound@example.test', 'enabled': True}
        self.kc = Mock()
        self.kc.get_user.return_value = self.remote
        self.kc.get_realm_roles_of_user.return_value = [{'name': 'user'}]
        self.patch = patch('accounts.management.commands.bind_keycloak_user.get_keycloak_admin', return_value=self.kc)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def bind(self, **options):
        return call_command('bind_keycloak_user', email='bound@example.test', sub=str(self.subject),
                            stdout=StringIO(), **options)

    def test_dry_run_does_not_bind_or_create(self):
        user = get_user_model().objects.create_user(email='bound@example.test')
        self.bind()
        user.profile.refresh_from_db()
        self.assertIsNone(user.profile.keycloak_id)

    def test_explicit_binding_keeps_local_user_id(self):
        user = get_user_model().objects.create_user(email='bound@example.test')
        self.bind(apply=True)
        user.refresh_from_db()
        self.assertEqual(user.profile.keycloak_id, self.subject)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.role, 'user')
        self.assertEqual(get_user_model().objects.get(email='bound@example.test').pk, user.pk)
        self.bind(apply=True)
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_bound_uuid_cannot_be_replaced(self):
        user = get_user_model().objects.create_user(email='bound@example.test')
        user.profile.keycloak_id = uuid4()
        user.profile.save()
        with self.assertRaises(CommandError):
            self.bind(apply=True)

    def test_remote_email_mismatch_is_rejected(self):
        self.remote['email'] = 'foreign@example.test'
        with self.assertRaises(CommandError):
            self.bind(apply=True, create_admin=True)
        self.assertFalse(get_user_model().objects.exists())

    def test_new_user_requires_admin_role_and_explicit_creation(self):
        with self.assertRaises(CommandError):
            self.bind(apply=True, create_admin=True)
        self.kc.get_realm_roles_of_user.return_value = [{'name': 'admin'}]
        self.bind(create_admin=True)
        self.assertFalse(get_user_model().objects.exists())
        self.bind(apply=True, create_admin=True)
        user = get_user_model().objects.get()
        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(user.profile.keycloak_id, self.subject)
