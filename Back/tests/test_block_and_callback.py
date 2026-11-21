import time
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections
from django.test import TestCase, TransactionTestCase

from accounts.roles import ADMIN_GROUP
from bookings.services import set_blocked
from .session import login

User = get_user_model()


class BlockAndCallbackTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(email='admin_test@example.test', role='admin')
        self.admin2 = User.objects.create_user(email='admin2_test@example.test', role='admin')
        self.student = User.objects.create_user(email='student_test@example.test', role='user')

    def test_admin_cannot_block_self_via_api(self):
        login(self.client, self.admin)
        response = self.client.post(
            f'/api/manage/users/{self.admin.pk}/block/',
            {'is_blocked': True, 'blocked_reason': 'test'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['detail'], 'Нельзя заблокировать собственную учётную запись')
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_blocked)

    def test_admin_cannot_block_self_via_service(self):
        with self.assertRaises(ValidationError) as ctx:
            set_blocked(self.admin.pk, actor=self.admin, is_blocked=True)
        self.assertIn('Нельзя заблокировать собственную учётную запись', str(ctx.exception))

    def test_cannot_block_last_active_administrator(self):
        # Блокируем второго администратора
        set_blocked(self.admin2.pk, actor=self.admin, is_blocked=True)
        self.admin2.refresh_from_db()
        self.assertTrue(self.admin2.is_blocked)

        # Теперь self.admin - единственный активный администратор. Попытка заблокировать его должна быть отклонена
        with self.assertRaises(ValidationError) as ctx:
            set_blocked(self.admin.pk, actor=None, is_blocked=True)
        self.assertIn('Нельзя заблокировать последнего активного администратора', str(ctx.exception))

    def test_admin_api_messages_differentiated(self):
        # 1. Обычный пользователь (не админ) -> "Недостаточно прав"
        login(self.client, self.student)
        response = self.client.get('/api/manage/users/')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['detail'], 'Недостаточно прав')

        # 2. Заблокированный пользователь -> "Учётная запись заблокирована"
        self.student.is_blocked = True
        self.student.save()
        login(self.client, self.student)
        response = self.client.get('/api/manage/users/')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['detail'], 'Учётная запись заблокирована')

        # 3. Заблокированный администратор -> "Учётная запись заблокирована"
        login(self.client, self.admin2)  # admin2 был заблокирован выше или заблокируем сейчас
        self.admin2.is_blocked = True
        self.admin2.save()
        login(self.client, self.admin2)
        response = self.client.get('/api/manage/users/')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['detail'], 'Учётная запись заблокирована')

    def test_blocked_user_login_failure_stops_loop_with_403(self):
        self.student.is_blocked = True
        self.student.blocked_reason = 'Нарушение правил'
        self.student.save()

        self.client.get('/oidc/authenticate/', {'next': '/profile.html'})
        session = self.client.session
        state = next(iter(session['oidc_states']))
        session['oidc_verified_exp'] = time.time() + 300
        session.save()

        with patch('mozilla_django_oidc.views.auth.authenticate', return_value=self.student):
            self.student.backend = 'accounts.backends.KeycloakOIDCAuthenticationBackend'
            response = self.client.get('/oidc/callback/', {'state': state, 'code': 'test-code'})

        # Должен возвращаться HTTP 403, а не редирект (302)
        self.assertEqual(response.status_code, 403)
        content = response.content.decode('utf-8')
        self.assertIn('Учётная запись заблокирована. Обратитесь к администратору.', content)
        self.assertIn('Нарушение правил', content)
        # Нет бесконечного редиректа
        self.assertNotIn('<meta http-equiv="refresh"', content)
        # Присутствуют ссылки на повторный вход и выход из SSO
        self.assertIn('/accounts/login/', content)
        self.assertIn('openid-connect/logout', content)
        # Сессия Django не создана
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_unblocked_user_can_login_again_without_restart(self):
        # Разблокируем пользователя
        self.student.is_blocked = False
        self.student.save()

        self.client.get('/oidc/authenticate/', {'next': '/profile.html'})
        session = self.client.session
        state = next(iter(session['oidc_states']))
        session['oidc_verified_exp'] = time.time() + 300
        session.save()

        with patch('mozilla_django_oidc.views.auth.authenticate', return_value=self.student):
            self.student.backend = 'accounts.backends.KeycloakOIDCAuthenticationBackend'
            response = self.client.get('/oidc/callback/', {'state': state, 'code': 'test-code'})

        # Успешный вход -> 302 на профиль
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/profile.html')


class ConcurrentAdminBlockTests(TransactionTestCase):
    def race(self, actions):
        barrier = Barrier(len(actions))

        def run(action):
            try:
                barrier.wait(timeout=5)
                action()
                return 'ok'
            except ValidationError:
                return 'rejected'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            futures = [pool.submit(run, action) for action in actions]
            return [f.result(timeout=15) for f in futures]

    def test_concurrent_admin_mutual_blocks_do_not_deadlock_and_keep_one_active(self):
        admin1 = User.objects.create_user(email='concurrent_admin1@example.test', role='admin')
        admin2 = User.objects.create_user(email='concurrent_admin2@example.test', role='admin')

        # admin1 пытается заблокировать admin2, а admin2 одновременно пытается заблокировать admin1
        results = self.race([
            lambda: set_blocked(admin2.pk, actor=admin1, is_blocked=True),
            lambda: set_blocked(admin1.pk, actor=admin2, is_blocked=True),
        ])

        # Ровно один запрос должен завершиться успешно ('ok'),
        # а второй отклониться ('rejected' с ValidationError о защите последнего активного администратора)
        self.assertEqual(results.count('ok'), 1)
        self.assertEqual(results.count('rejected'), 1)

        # Проверяем, что в базе остался ровно один активный администратор
        active_admins = User.objects.filter(role='admin', is_blocked=False).count()
        self.assertEqual(active_admins, 1)
