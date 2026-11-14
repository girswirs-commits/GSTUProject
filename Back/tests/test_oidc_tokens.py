import time
from uuid import uuid4
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from django.conf import settings
from django.core.exceptions import SuspiciousOperation
from django.test import SimpleTestCase
from requests.exceptions import Timeout

from accounts.backends import KeycloakOIDCAuthenticationBackend


class TokenValidationTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.backend = KeycloakOIDCAuthenticationBackend()
        self.backend.OIDC_RP_IDP_SIGN_KEY = self.key.public_key()
        self.claims = {
            'iss': settings.OIDC_OP_ISSUER, 'aud': settings.OIDC_RP_CLIENT_ID,
            'exp': int(time.time()) + 300, 'iat': int(time.time()),
            'sub': str(uuid4()), 'nonce': 'browser-nonce', 'roles': ['user'],
        }

    def token(self, **extra):
        return jwt.encode({**self.claims, **extra}, self.key, algorithm='RS256')

    def verify(self, token, nonce='browser-nonce'):
        return self.backend.verify_token(token, nonce=nonce)

    def test_accepts_signed_id_token_for_configured_issuer_and_client(self):
        self.assertEqual(self.verify(self.token()), self.claims)

    def test_rejects_wrong_issuer_audience_expiry_subject_and_nonce(self):
        for changes in ({'iss': 'http://foreign/realms/gstu'}, {'aud': 'other-client'},
                        {'exp': int(time.time()) - 1}, {'sub': 'not-a-uuid'},
                        {'nonce': 'foreign-nonce'}, {'azp': 'other-client'},
                        {'aud': [settings.OIDC_RP_CLIENT_ID, 'another']}):
            with self.subTest(changes=changes), self.assertRaises(SuspiciousOperation):
                self.verify(self.token(**changes))
        with self.assertRaises(SuspiciousOperation):
            self.verify(self.token(), nonce=None)

    def test_requires_expiry_and_other_essential_claims(self):
        for name in ('iss', 'aud', 'exp', 'iat', 'sub', 'nonce'):
            claims = {key: value for key, value in self.claims.items() if key != name}
            with self.subTest(name=name), self.assertRaises(SuspiciousOperation):
                self.verify(jwt.encode(claims, self.key, algorithm='RS256'))

    def test_rejects_forged_signature_and_unsecured_algorithm(self):
        foreign = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        for token in (jwt.encode(self.claims, foreign, algorithm='RS256'),
                      jwt.encode(self.claims, '', algorithm='none'),
                      jwt.encode(self.claims, 'x'*48, algorithm='HS256')):
            with self.assertRaises(SuspiciousOperation):
                self.verify(token)

    def test_userinfo_subject_must_match_and_network_errors_do_not_fallback(self):
        with patch('mozilla_django_oidc.auth.OIDCAuthenticationBackend.get_userinfo',
                   return_value={'sub': str(uuid4()), 'email': 'other@example.test'}):
            with self.assertRaises(SuspiciousOperation):
                self.backend.get_userinfo('access', 'id', self.claims)
        with patch('mozilla_django_oidc.auth.OIDCAuthenticationBackend.get_userinfo', side_effect=Timeout):
            with self.assertRaises(Timeout):
                self.backend.get_userinfo('access', 'id', self.claims)

    def test_roles_are_taken_from_validated_id_token(self):
        with patch('mozilla_django_oidc.auth.OIDCAuthenticationBackend.get_userinfo',
                   return_value={'sub': self.claims['sub'], 'roles': ['admin'], 'email': 'user@example.test'}):
            claims = self.backend.get_userinfo('access', 'id', self.claims)
        self.assertEqual(claims['roles'], ['user'])

    def test_malformed_tokens_fail_without_network(self):
        for token in ('not-a-jwt', '', None):
            with self.subTest(token=token), self.assertRaises(SuspiciousOperation):
                self.verify(token)
