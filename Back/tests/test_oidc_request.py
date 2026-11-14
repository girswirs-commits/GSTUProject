from urllib.parse import parse_qs, urlsplit

from django.test import TestCase


class OIDCRequestTests(TestCase):
    def test_code_flow_stores_state_nonce_and_pkce_verifier(self):
        response = self.client.get('/oidc/authenticate/?next=/bookings/my/')
        self.assertEqual(response.status_code, 302)
        query = parse_qs(urlsplit(response.url).query)
        self.assertEqual(query['response_type'], ['code'])
        self.assertEqual(query['code_challenge_method'], ['S256'])
        self.assertTrue(query['code_challenge'][0])
        state = self.client.session['oidc_states'][query['state'][0]]
        self.assertEqual(state['nonce'], query['nonce'][0])
        self.assertTrue(state['code_verifier'])
