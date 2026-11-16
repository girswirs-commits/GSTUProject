"""Проверки UUID и аудита на фактической unmanaged Liquibase-схеме."""
from io import StringIO
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase


class IdentitySchemaTests(TestCase):
    def test_valid_uuid_and_nulls_audit_without_replacing_users(self):
        User = get_user_model()
        subject = uuid4()
        user = User.objects.create_user(email='one@example.test', keycloak_id=str(subject))
        User.objects.create_user(email='two@example.test')
        call_command('audit_keycloak_ids', stdout=StringIO())
        user.refresh_from_db()
        self.assertEqual(user.keycloak_id, str(subject))
        self.assertFalse(user.has_usable_password())
        self.assertFalse(user.is_staff)

    def test_invalid_uuid_audit_is_readonly(self):
        user = get_user_model().objects.create_user(email='one@example.test', keycloak_id='broken')
        with self.assertRaises(CommandError):
            call_command('audit_keycloak_ids', stdout=StringIO(), stderr=StringIO())
        user.refresh_from_db()
        self.assertEqual(user.keycloak_id, 'broken')

    def test_duplicate_normalized_uuid_is_reported(self):
        subject = str(uuid4())
        User = get_user_model()
        User.objects.create_user(email='one@example.test', keycloak_id=subject)
        User.objects.create_user(email='two@example.test', keycloak_id=subject.upper())
        with self.assertRaises(CommandError):
            call_command('audit_keycloak_ids', stdout=StringIO(), stderr=StringIO())
