import time
import secrets
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import authenticate, get_user_model
from django.test import Client, TestCase
from requests.exceptions import Timeout

from .session import login


class SessionFlowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email='session@example.test')

    def test_external_next_is_rejected_at_both_entries(self):
        for value in ('https://evil.test/', '//evil.test/', 'javascript:alert(1)'):
            response = self.client.get('/accounts/login/', {'next': value})
            self.assertEqual(parse_qs(urlsplit(response.url).query)['next'], ['/'])
        login(self.client, self.user)
        for path in ('/accounts/login/', '/oidc/authenticate/'):
            response = self.client.get(path, {'next': '//evil.test/'})
            self.assertEqual(response.url, '/')

    def test_local_password_does_not_authenticate(self):
        password = secrets.token_urlsafe(32)
        self.user.set_password(password)
        self.user.save()
        self.assertIsNone(authenticate(username=self.user.email, password=password))
        self.assertEqual(self.client.post('/accounts/login/', {}).status_code, 405)

    def test_logout_requires_post_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        login(client, self.user)
        self.assertEqual(client.get('/accounts/logout/').status_code, 405)
        self.assertEqual(client.post('/accounts/logout/').status_code, 403)
        client.get('/api/auth/csrf/')
        response = client.post('/accounts/logout/', {}, HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('_auth_user_id', client.session)

    def test_admin_uses_oidc_and_non_staff_does_not_loop(self):
        response = self.client.get('/admin/login/', {'next': '/admin/'})
        self.assertTrue(response.url.startswith('/oidc/authenticate/'))
        login(self.client, self.user)
        self.assertEqual(self.client.get('/admin/login/').status_code, 403)

    def test_stale_session_refreshes_get_with_pkce_and_blocks_post(self):
        login(self.client, self.user)
        session = self.client.session
        session['oidc_id_token_expiration'] = 0
        session.save()
        response = self.client.get('/bookings/my/')
        query = parse_qs(urlsplit(response.url).query)
        self.assertEqual(query['prompt'], ['none'])
        self.assertEqual(query['code_challenge_method'], ['S256'])
        self.assertEqual(self.client.post('/csv-import/upload/', {}).status_code, 403)

    def test_callback_consumes_state_and_uses_plain_safe_redirect(self):
        self.client.get('/oidc/authenticate/', {'next': '/bookings/my/'})
        session = self.client.session
        state = next(iter(session['oidc_states']))
        session['oidc_verified_exp'] = time.time() + 300
        session.save()
        with patch('mozilla_django_oidc.views.auth.authenticate', return_value=self.user):
            self.user.backend = 'accounts.backends.KeycloakOIDCAuthenticationBackend'
            response = self.client.get('/oidc/callback/', {'state': state, 'code': 'test-code'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/bookings/my/')
        self.assertNotIn(state, self.client.session['oidc_states'])
        replay_resp = self.client.get('/oidc/callback/', {'state': state, 'code': 'test-code'})
        self.assertEqual(replay_resp.status_code, 400)
        # Нажатие стрелочки "Назад" в браузере не должно разлогинивать авторизованного пользователя
        self.assertIn('_auth_user_id', self.client.session)
        self.assertIn('window.location.replace', replay_resp.content.decode())

    def test_callback_network_failure_closes_local_session(self):
        self.client.get('/oidc/authenticate/')
        state = next(iter(self.client.session['oidc_states']))
        with patch('mozilla_django_oidc.views.auth.authenticate', side_effect=Timeout):
            response = self.client.get('/oidc/callback/', {'state': state, 'code': 'test-code'})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_provider_rejecting_code_is_auth_error_not_network_unavailability(self):
        from requests import Response
        from requests.exceptions import HTTPError
        self.client.get('/oidc/authenticate/')
        state = next(iter(self.client.session['oidc_states']))
        rejected = Response()
        rejected.status_code = 400
        with patch('mozilla_django_oidc.views.auth.authenticate', side_effect=HTTPError(response=rejected)):
            response = self.client.get('/oidc/callback/', {'state': state, 'code': 'test-code'})
        self.assertEqual(response.status_code, 400)

    def test_expired_api_session_returns_json_and_can_restart_oidc(self):
        login(self.client, self.user)
        session = self.client.session
        session['oidc_id_token_expiration'] = 0
        session.save()
        for method in (self.client.get, self.client.post):
            response = method('/api/bookings/')
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()['login_url'], '/accounts/login/?refresh=1')
        response = self.client.get('/accounts/login/?refresh=1')
        self.assertTrue(response.url.startswith('/oidc/authenticate/'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_json_logout_returns_keycloak_end_session_url(self):
        login(self.client, self.user)
        session = self.client.session
        session['oidc_id_token'] = 'test-id-token'
        session.save()
        response = self.client.post('/api/auth/logout/')
        self.assertEqual(response.status_code, 200)
        query = parse_qs(urlsplit(response.json()['logout_url']).query)
        self.assertEqual(query['id_token_hint'], ['test-id-token'])
        self.assertNotIn('_auth_user_id', self.client.session)
