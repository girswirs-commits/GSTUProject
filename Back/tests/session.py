import time


def login(client, user):
    client.force_login(user, backend='accounts.backends.KeycloakOIDCAuthenticationBackend')
    session = client.session
    session['oidc_id_token_expiration'] = time.time() + 300
    session.save()
