from .session import login
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.backends import KeycloakOIDCAuthenticationBackend
from accounts.roles import ADMIN_GROUP


class RoleTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email='admin@gstu.by')
        self.subject = uuid4()
        self.user.profile.keycloak_id = self.subject
        self.user.profile.save()
        self.backend = KeycloakOIDCAuthenticationBackend()

    def sync(self, roles):
        return self.backend.update_user(self.user, {
            'sub': str(self.subject), 'email': self.user.email, 'roles': roles,
        })

    def test_email_does_not_grant_admin(self):
        self.sync(['user'])
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
        self.assertEqual(self.user.profile.role, 'user')

    def test_admin_has_only_equipment_permissions_and_can_be_revoked(self):
        self.user.is_superuser = True
        self.user.save()
        self.sync(['admin'])
        self.assertTrue(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
        self.assertTrue(self.user.has_perm('equipment.change_equipment'))
        self.assertTrue(self.user.has_perm('accounts.change_userprofile'))
        self.assertFalse(self.user.has_perm('accounts.change_user'))
        self.assertFalse(self.user.has_perm('auth.change_group'))
        self.sync(['user'])
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
        self.assertFalse(self.user.groups.filter(name=ADMIN_GROUP).exists())
        self.assertFalse(self.user.has_perm('equipment.change_equipment'))

    def test_missing_role_revokes_privileges_and_rejects_login(self):
        self.sync(['admin'])
        self.assertIsNone(self.sync([]))
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)

    def test_user_cannot_upload_csv(self):
        self.sync(['user'])
        login(self.client, self.user)
        response = self.client.post('/csv-import/upload/', {})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/equipment/')
