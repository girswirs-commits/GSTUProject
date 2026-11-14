from uuid import uuid4

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class IdentityMigrationTests(TransactionTestCase):
    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate([('accounts', '0001_initial')])
        apps = executor.loader.project_state([('accounts', '0001_initial')]).apps
        self.User = apps.get_model('accounts', 'User')
        self.Profile = apps.get_model('accounts', 'UserProfile')

    def tearDown(self):
        # Удаляем только записи этой тестовой БД до возврата к актуальной схеме.
        self.Profile.objects.all().delete()
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def profile(self, email, value):
        user = self.User.objects.create(email=email, username=email)
        return self.Profile.objects.create(user=user, keycloak_id=value)

    def migrate(self):
        MigrationExecutor(connection).migrate([('accounts', '0002_unique_keycloak_uuid')])

    def test_normalizes_empty_and_uuid_without_replacing_users(self):
        subject = uuid4()
        profile = self.profile('one@example.test', ' ' + str(subject).upper() + ' ')
        empty = self.profile('two@example.test', ' ')
        self.migrate()
        from accounts.models import UserProfile
        self.assertEqual(UserProfile.objects.get(pk=profile.pk).keycloak_id, subject)
        self.assertEqual(UserProfile.objects.get(pk=profile.pk).user_id, profile.user_id)
        self.assertIsNone(UserProfile.objects.get(pk=empty.pk).keycloak_id)

    def test_duplicate_normalized_uuid_stops_before_changes(self):
        subject = str(uuid4())
        profile = self.profile('one@example.test', subject.upper())
        self.profile('two@example.test', subject)
        with self.assertRaisesMessage(RuntimeError, 'повтор UUID'):
            self.migrate()
        self.assertEqual(self.Profile.objects.get(pk=profile.pk).keycloak_id, subject.upper())

    def test_invalid_uuid_stops_migration(self):
        self.profile('one@example.test', 'broken')
        with self.assertRaisesMessage(RuntimeError, 'невалидный UUID'):
            self.migrate()

    def test_old_passwords_and_privileges_are_disabled_without_replacing_users(self):
        import secrets
        from django.contrib.auth.hashers import make_password, is_password_usable
        profile = self.profile('one@example.test', str(uuid4()))
        self.User.objects.filter(pk=profile.user_id).update(
            password=make_password(secrets.token_urlsafe(24)), is_staff=True, is_superuser=True,
        )
        MigrationExecutor(connection).migrate([('accounts', '0003_disable_local_passwords')])
        from accounts.models import User
        user = User.objects.get(pk=profile.user_id)
        self.assertFalse(is_password_usable(user.password))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(user.profile.pk, profile.pk)
