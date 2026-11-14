from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from accounts.backends import KeycloakOIDCAuthenticationBackend
from accounts.roles import ADMIN_GROUP
from bookings.models import Booking
from equipment.models import Category, Equipment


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
        self.sync(['student'])
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
        self.assertEqual(self.user.profile.role, 'student')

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
        self.sync(['teacher'])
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

    def test_student_and_teacher_cannot_upload_csv(self):
        self.client.force_login(self.user)
        for role in ('student', 'teacher'):
            self.sync([role])
            response = self.client.post('/csv-import/upload/', {})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.url, '/equipment/')

    def test_teacher_can_book_for_fourteen_days_without_admin_rights(self):
        category = Category.objects.create(name='Приборы', slug='devices')
        equipment = Equipment.objects.create(name='Плата', inventory_number='roles-1', category=category)
        today = timezone.localdate()
        booking = Booking(user=self.user, equipment=equipment, start_date=today,
                          end_date=today + timedelta(days=13))
        self.sync(['student'])
        with self.assertRaises(ValidationError):
            booking.clean()
        self.sync(['teacher'])
        booking.clean()
        self.assertFalse(self.user.is_staff)
