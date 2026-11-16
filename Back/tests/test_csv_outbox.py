from concurrent.futures import ThreadPoolExecutor
from django.db import connections, transaction
from .schema import SchemaTransactionTestCase
from copy import deepcopy
from io import BytesIO, StringIO
from uuid import uuid4
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone
from keycloak.exceptions import KeycloakGetError

from csv_import.services import import_users_from_csv
from keycloak_sync.exceptions import KeycloakSyncError
from keycloak_sync.models import SyncJob
from keycloak_sync.worker import process_batch


class FakeKeycloak:
    def __init__(self):
        self.users = {}
        self.roles = {}
        self.created = 0
        self.fail_after_create = False
        self.password = None

    def get_users(self, query):
        return [deepcopy(user) for user in self.users.values() if user['email'] == query['email']]

    def get_user(self, subject):
        if subject not in self.users:
            raise KeycloakGetError('missing', response_code=404)
        return deepcopy(self.users[subject])

    def create_user(self, payload):
        subject = str(uuid4())
        self.users[subject] = {'id': subject, **deepcopy(payload)}
        self.created += 1
        if self.fail_after_create:
            self.fail_after_create = False
            raise KeycloakSyncError('Неизвестный результат создания, повторить.')
        return subject

    def update_user(self, subject, payload):
        self.users[subject].update(deepcopy(payload))

    def get_realm_roles_of_user(self, subject):
        return [{'name': role} for role in self.roles.get(subject, [])]

    def get_realm_role(self, role):
        return {'name': role}

    def assign_realm_roles(self, subject, roles):
        self.roles[subject] = [role['name'] for role in roles]

    def set_user_password(self, subject, password, temporary):
        self.password = password
        self.temporary = temporary


class CSVOutboxTests(TestCase):
    data = b'email,first_name,last_name,role,group_name\none@example.test,Ivan,Ivanov,user,IT-31\n'

    def setUp(self):
        self.kc = FakeKeycloak()
        self.patch = patch('keycloak_sync.worker.get_keycloak_admin', return_value=self.kc)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def upload(self):
        return import_users_from_csv(BytesIO(self.data))

    def retry_now(self):
        SyncJob.objects.update(next_retry=timezone.now())

    def test_import_does_not_call_keycloak_and_reuses_job(self):
        with patch('keycloak_sync.client.get_keycloak_admin') as client:
            self.assertTrue(self.upload()['success'])
            self.upload()
        client.assert_not_called()
        self.assertEqual(SyncJob.objects.count(), 1)
        self.assertFalse(get_user_model().objects.get().has_usable_password())
        self.assertEqual(SyncJob.objects.get().state, 'pending')

    def test_names_survive_reload_and_name_change_requeues_sync(self):
        self.upload()
        process_batch()
        user = get_user_model().objects.get()
        self.assertEqual((user.first_name, user.last_name), ('Ivan', 'Ivanov'))
        self.assertEqual(self.kc.users[str(user.keycloak_id)]['firstName'], 'Ivan')
        report = import_users_from_csv(BytesIO(self.data.replace(b'Ivan,Ivanov', b'Petr,Petrov')))
        self.assertEqual(report['queued'], 1)
        process_batch()
        self.assertEqual(self.kc.users[str(user.keycloak_id)]['firstName'], 'Petr')

    def test_admin_json_csv_import_and_sync_status(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        from .session import login
        admin = get_user_model().objects.create_user(email='admin@example.test', role='admin')
        login(self.client, admin)
        response = self.client.post('/api/manage/users/import/', {'csv_file': SimpleUploadedFile('users.csv', self.data)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['queued'], 1)
        self.assertEqual(self.client.get('/api/manage/users/sync-jobs/').json()[0]['state'], 'pending')

    def test_database_error_rolls_back_users_and_job_together(self):
        from django.db import IntegrityError
        with patch('keycloak_sync.models.SyncJob.objects.get_or_create', side_effect=IntegrityError):
            self.assertFalse(self.upload()['success'])
        self.assertEqual(get_user_model().objects.count(), 0)
        self.assertEqual(SyncJob.objects.count(), 0)

    def test_success_repeated_import_keeps_uuid_and_issued_password(self):
        self.upload()
        self.assertEqual(process_batch(), 1)
        user = get_user_model().objects.get()
        subject = user.profile.keycloak_id
        self.assertEqual(self.kc.roles[str(subject)], ['user'])
        password_hash = user.password
        self.upload()
        self.assertEqual(get_user_model().objects.get(pk=user.pk).password, password_hash)
        self.assertEqual(process_batch(), 0)
        user.profile.refresh_from_db()
        self.assertEqual(user.profile.keycloak_id, subject)
        self.assertEqual(self.kc.created, 1)

    def test_unavailable_keycloak_keeps_durable_job_for_retry(self):
        self.upload()
        with patch('keycloak_sync.worker.get_keycloak_admin', side_effect=KeycloakSyncError('Недоступен')):
            process_batch()
        job = SyncJob.objects.get()
        self.assertEqual(job.state, 'failed')
        self.assertEqual(job.attempts, 1)
        self.assertIsNotNone(job.next_retry)
        self.retry_now()
        process_batch()
        self.assertEqual(SyncJob.objects.get().state, 'synced')

    def test_lost_create_response_stops_for_manual_verification_without_duplicates(self):
        self.upload()
        self.kc.fail_after_create = True
        process_batch()
        self.assertIsNone(get_user_model().objects.get().profile.keycloak_id)
        self.retry_now()
        process_batch()
        self.assertEqual(self.kc.created, 1)
        job = SyncJob.objects.get()
        self.assertEqual(job.state, 'failed')
        self.assertIsNone(job.next_retry)
        self.assertIn('bind_keycloak_user', job.last_error)
        self.assertIsNone(get_user_model().objects.get().profile.keycloak_id)
        # Оператор сверил UUID и роль через Keycloak, затем явно связал профиль.
        subject = next(iter(self.kc.users))
        self.kc.roles[subject] = ['user']
        with patch('accounts.management.commands.bind_keycloak_user.get_keycloak_admin', return_value=self.kc):
            call_command('bind_keycloak_user', email='one@example.test', sub=subject,
                         apply=True, stdout=StringIO())
        self.retry_now()
        process_batch()
        self.assertEqual(SyncJob.objects.get().state, 'synced')
        self.assertEqual(self.kc.created, 1)

    def test_foreign_email_is_never_adopted(self):
        subject = str(uuid4())
        self.kc.users[subject] = {'id': subject, 'email': 'one@example.test', 'attributes': {}}
        self.upload()
        process_batch()
        job = SyncJob.objects.get()
        self.assertEqual(job.state, 'failed')
        self.assertIsNone(job.next_retry)
        self.assertIsNone(get_user_model().objects.get().profile.keycloak_id)
        self.assertEqual(self.kc.users[subject]['attributes'], {})

    def test_missing_known_uuid_is_not_replaced_by_same_email(self):
        self.upload()
        process_batch()
        subject = str(get_user_model().objects.get().profile.keycloak_id)
        del self.kc.users[subject]
        other = str(uuid4())
        self.kc.users[other] = {'id': other, 'email': 'one@example.test', 'attributes': {}}
        SyncJob.objects.update(state='pending')
        process_batch()
        self.assertEqual(str(get_user_model().objects.get().profile.keycloak_id), subject)
        self.assertEqual(SyncJob.objects.get().state, 'failed')

    def test_initial_password_is_temporary_not_stored_and_not_reset_by_reimport(self):
        self.upload()
        process_batch()
        output = StringIO()
        with patch('keycloak_sync.management.commands.set_initial_password.get_keycloak_admin', return_value=self.kc):
            call_command('set_initial_password', email='one@example.test', stdout=output)
            self.assertTrue(self.kc.temporary)
            self.assertEqual(self.kc.password, output.getvalue().strip())
            with self.assertRaises(CommandError):
                call_command('set_initial_password', email='one@example.test', stdout=StringIO())
        self.upload()
        self.assertIsNotNone(SyncJob.objects.get().credentials_issued_at)
        self.assertNotIn(self.kc.password, repr(list(SyncJob.objects.values())))
        self.assertFalse(get_user_model().objects.get().has_usable_password())




class WorkerLockTests(SchemaTransactionTestCase):
    def test_worker_skips_user_locked_by_import(self):
        user = get_user_model().objects.create_user(email='locked@example.test')
        SyncJob.objects.create(user=user)
        def worker():
            try:
                return process_batch()
            finally:
                connections.close_all()
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=user.pk)
            with patch('keycloak_sync.worker.get_keycloak_admin') as client:
                with ThreadPoolExecutor(max_workers=1) as executor:
                    self.assertEqual(executor.submit(worker).result(timeout=5), 0)
                client.assert_not_called()
        self.assertEqual(SyncJob.objects.get(user=user).state, 'pending')
