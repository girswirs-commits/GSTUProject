#!/usr/bin/env python3
"""Проверка изолированного демонстрационного стенда. Создаёт тестовые записи.
Python 3.10+, Docker Compose. Пароли и токены не выводит.
"""
import argparse
from html.parser import HTMLParser
from http.cookiejar import CookieJar, DefaultCookiePolicy
import json
import re
from pathlib import Path
import secrets
import subprocess
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen

ROOT = Path(__file__).resolve().parent.parent


def ok(message):
    print('OK: ' + message, flush=True)


def api(url, *, token=None, data=None, method='GET', form=False, expected=200):
    headers = {'Authorization': 'Bearer ' + token} if token else {}
    body = None
    if data is not None:
        headers['Content-Type'] = 'application/x-www-form-urlencoded' if form else 'application/json'
        body = (urlencode(data) if form else json.dumps(data)).encode()
    try:
        with urlopen(Request(url, data=body, headers=headers, method=method), timeout=20) as response:
            assert response.status == expected
            body = response.read()
            return json.loads(body) if body else None
    except HTTPError as error:
        if error.code == expected:
            return None
        raise RuntimeError(f'API {urlsplit(url).path}: HTTP {error.code}') from None


class Forms(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms, self.current = [], None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form':
            self.current = {'action': attrs.get('action', ''), 'id': attrs.get('id', ''), 'fields': {}, 'files': []}
            self.forms.append(self.current)
        if tag == 'input' and self.current is not None and attrs.get('name'):
            if attrs.get('type') == 'file':
                self.current['files'].append(attrs['name'])
            else:
                self.current['fields'][attrs['name']] = attrs.get('value', '')

    def handle_endtag(self, tag):
        if tag == 'form':
            self.current = None

    @classmethod
    def parse(cls, text):
        parser = cls()
        parser.feed(text)
        return parser.forms


class LocalhostCookies(DefaultCookiePolicy):
    def return_ok_secure(self, cookie, request):
        # Браузеры считают HTTP localhost доверенным; CookieJar требует поправку.
        if urlsplit(request.full_url).hostname in ('localhost', '127.0.0.1'):
            return True
        return super().return_ok_secure(cookie, request)


class Browser:
    def __init__(self, origin, keycloak):
        self.origin, self.keycloak = origin, keycloak
        self.opener = build_opener(HTTPCookieProcessor(CookieJar(policy=LocalhostCookies())))

    def request(self, path, *, data=None, headers=None, method=None, expected=200):
        url = path if path.startswith('http') else self.origin + path
        try:
            with self.opener.open(Request(url, data=data, headers=headers or {}, method=method), timeout=25) as response:
                assert response.status == expected, f'Browser HTTP {response.status}, expected {expected}'
                return response.geturl(), response.read().decode()
        except HTTPError as error:
            if error.code == expected:
                return error.geturl(), error.read().decode()
            raise RuntimeError(f'Browser {urlsplit(url).path}: HTTP {error.code}') from None

    def login(self, email, password):
        _, html = self.request('/oidc/authenticate/?next=/accounts/profile/')
        form = next(form for form in Forms.parse(html) if form['id'] == 'kc-form-login')
        assert urlsplit(form['action']).netloc == urlsplit(self.keycloak).netloc
        form['fields'].update(username=email, password=password)
        url, html = self.request(form['action'], data=urlencode(form['fields']).encode())
        updates = [form for form in Forms.parse(html) if 'password-new' in form['fields']]
        if updates:
            form = updates[0]
            password = secrets.token_urlsafe(24)
            form['fields'].update({'password-new': password, 'password-confirm': password})
            url, html = self.request(form['action'], data=urlencode(form['fields']).encode())
        assert urlsplit(url).path == '/accounts/profile/', 'OIDC did not reach Django profile'
        return password

    def post(self, path, fields=None, *, page='/equipment/', expected=200):
        _, html = self.request(page)
        csrf = next(form['fields']['csrfmiddlewaretoken'] for form in Forms.parse(html) if 'csrfmiddlewaretoken' in form['fields'])
        values = {'csrfmiddlewaretoken': csrf, **(fields or {})}
        return self.request(path, data=urlencode(values).encode(), headers={'Referer': self.origin + page}, expected=expected)

    def upload(self, data):
        _, html = self.request('/csv-import/upload/')
        form = next(form for form in Forms.parse(html) if 'csv_file' in form['files'])
        boundary = secrets.token_hex(20)
        body = b''
        for name, value in form['fields'].items():
            body += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="csv_file"; filename="smoke.csv"\r\nContent-Type: text/csv\r\n\r\n'.encode()
        body += data + f'\r\n--{boundary}--\r\n'.encode()
        url, _ = self.request('/csv-import/upload/', data=body, headers={'Content-Type': 'multipart/form-data; boundary=' + boundary, 'Referer': self.origin + '/csv-import/upload/'})
        assert urlsplit(url).path == '/csv-import/upload/'

    def logout(self):
        self.post('/accounts/logout/')
        url, _ = self.request('/bookings/my/')
        assert urlsplit(url).path == '/accounts/login/'
        _, html = self.request('/oidc/authenticate/')
        assert any(form['id'] == 'kc-form-login' for form in Forms.parse(html)), 'Keycloak SSO still active'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', type=Path, default=ROOT / '.env')
    parser.add_argument('--restart', action='store_true', help='down/up без удаления volume, проверить сохранность')
    parser.add_argument('--reset-demo-admin', action='store_true', help='Повтор теста: сбросить пароль admin только в project gstu-demo-verify-*')
    args = parser.parse_args()
    env = dict(line.split('=', 1) for line in args.env_file.read_text(encoding='utf-8').splitlines() if line and not line.startswith('#') and '=' in line)
    origin, keycloak = env['APP_ORIGIN'], env['KEYCLOAK_SERVER_URL']
    assert urlsplit(origin).hostname == 'localhost' and urlsplit(keycloak).hostname == 'localhost'
    compose = ['docker', 'compose', '--env-file', str(args.env_file.resolve())]

    def docker(*command, expected=0):
        result = subprocess.run(compose + list(command), cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        if result.returncode != expected:
            raise RuntimeError('Docker command failed: ' + command[0] + f' (exit {result.returncode})')
        return result.stdout.strip()

    def db(expression):
        code = 'import json; from django.contrib.auth import get_user_model; from bookings.models import Booking; from equipment.models import Equipment; from keycloak_sync.models import SyncJob; from django_apscheduler.models import DjangoJob; from django.utils import timezone; User=get_user_model(); print(json.dumps(' + expression + ',default=str))'
        output = docker('exec', '-T', 'web', 'python', 'manage.py', 'shell', '-v', '0', '-c', code)
        return json.loads(output.splitlines()[-1])

    def wait_jobs(emails, expected='synced'):
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            rows = db(f"list(SyncJob.objects.filter(user__email__in={emails!r}).values('state','attempts','last_error','next_retry'))")
            if len(rows) == len(emails) and all(row['state'] == expected for row in rows):
                return rows
            if expected == 'synced' and any(row['state'] == 'failed' and row['next_retry'] is None for row in rows):
                raise RuntimeError('CSV job needs attention: ' + next(row['last_error'] for row in rows if row['state'] == 'failed'))
            time.sleep(1)
        raise RuntimeError('Timed out waiting for CSV jobs')

    running = set(docker('ps', '--status', 'running', '--services').splitlines())
    assert {'db', 'keycloak', 'web', 'worker', 'scheduler'} <= running
    assert api(origin + '/health/')['status'] == 'ok'
    docker('exec', '-T', 'web', 'python', 'manage.py', 'check')
    docker('exec', '-T', 'web', 'python', 'manage.py', 'makemigrations', '--check', '--dry-run')
    ok('all services, health, Django check and migration state')
    app_db = docker('exec', '-T', 'db', 'psql', '-U', 'gstu_app', '-d', 'gstu', '-Atc', 'SELECT current_database(),current_user,current_schema()')
    assert app_db == 'gstu|gstu_app|app'
    docker('exec', '-T', 'db', 'psql', '-U', 'gstu_app', '-d', 'gstu', '-c', 'SELECT count(*) FROM keycloak.user_entity', expected=1)
    docker('exec', '-T', 'db', 'psql', '-U', 'gstu_keycloak', '-d', 'gstu', '-c', 'SELECT count(*) FROM app.accounts_user', expected=1)
    ok('one application database, separate schemas and denied cross-schema access')
    base = keycloak + '/realms/gstu'
    admin_api = keycloak + '/admin/realms/gstu'
    def service_token():
        return api(base + '/protocol/openid-connect/token', method='POST', form=True, data={'grant_type':'client_credentials','client_id':'gstu-provisioner','client_secret':env['KEYCLOAK_SERVICE_CLIENT_SECRET']})['access_token']
    token = service_token()
    api(admin_api, token=token, method='PUT', data={}, expected=403)
    if args.reset_demo_admin:
        assert env['COMPOSE_PROJECT_NAME'].startswith('gstu-demo-verify-'), 'Reset is restricted to isolated verification projects'
        users = api(admin_api + '/users?' + urlencode({'email':env['APP_ADMIN_EMAIL'],'exact':'true'}), token=token)
        assert len(users) == 1
        api(admin_api + '/users/' + users[0]['id'] + '/reset-password', token=token, method='PUT', data={'type':'password','value':env['APP_ADMIN_PASSWORD'],'temporary':True}, expected=204)
    admin = Browser(origin, keycloak)
    admin_password = admin.login(env['APP_ADMIN_EMAIL'], env['APP_ADMIN_PASSWORD'])
    _, html = admin.request('/admin/')
    assert 'Администрирование' in html or 'администрирование' in html or 'Site administration' in html
    css = re.search(r'href="(/static/[^"]+\.css)"', html)
    assert css
    assert len(admin.request(css.group(1))[1]) > 100
    flags = db(f"list(User.objects.filter(email={env['APP_ADMIN_EMAIL']!r}).values('is_staff','is_superuser'))")[0]
    assert flags == {'is_staff':True,'is_superuser':False}
    ok('service realm update denied; admin email login, first password change and Django admin SSO')
    suffix = secrets.token_hex(6)
    emails = [f'smoke-student-{suffix}@example.test', f'smoke-staff-{suffix}@example.test']
    csv_data = ('email,first_name,last_name,role,group_name\n' + ''.join(f'{email},Demo,User,user,IT-{index}\n' for index,email in enumerate(emails))).encode()
    admin.upload(csv_data)
    wait_jobs(emails)
    original = db(f"list(User.objects.filter(email__in={emails!r}).order_by('email').values('id','email','profile__keycloak_id'))")
    for row in original:
        remote = api(admin_api + '/users/' + row['profile__keycloak_id'], token=token)
        assert remote.get('attributes', {}).get('group_name') == ['IT-' + str(emails.index(row['email']))]
    admin.upload(csv_data)
    wait_jobs(emails)
    assert db(f"list(User.objects.filter(email__in={emails!r}).order_by('email').values('id','email','profile__keycloak_id'))") == original
    passwords, browsers = [], []
    for email in emails:
        password = docker('exec','-T','web','python','manage.py','set_initial_password','--email',email).splitlines()[-1]
        browser = Browser(origin, keycloak)
        passwords.append(browser.login(email, password))
        browsers.append(browser)
        url, _ = browser.request('/csv-import/upload/')
        assert urlsplit(url).path == '/equipment/'
        browser.request('/admin/', expected=403)
    ok('real CSV upload, worker, stable UUID on repeated import, temporary passwords, user access restrictions')
    equipment = db("Equipment.objects.filter(status='available',is_active=True).order_by('pk').values('id','inventory_number').first()")
    today = db('timezone.localdate().isoformat()')
    browsers[0].post('/bookings/create/', {'equipment':equipment['id'],'start_date':today,'end_date':today}, page='/bookings/create/')
    booking = db(f"Booking.objects.filter(user__email={emails[0]!r}).latest('pk').pk")
    browsers[0].request(f'/bookings/{booking}/cancel/', expected=405)
    browsers[1].post(f'/bookings/{booking}/cancel/', expected=404)
    browsers[1].post(f'/bookings/{booking}/action/issue/', expected=403)
    assert db(f"Booking.objects.get(pk={booking}).status") == 'active'
    admin.post(f'/bookings/{booking}/action/issue/', page='/bookings/manage/')
    assert db(f"Booking.objects.get(pk={booking}).status") == 'issued'
    admin.post(f'/bookings/{booking}/action/return/', page='/bookings/manage/')
    assert db(f"Booking.objects.get(pk={booking}).status") == 'returned'
    browsers[0].post('/bookings/create/', {'equipment':equipment['id'],'start_date':today,'end_date':today}, page='/bookings/create/')
    cancelled = db(f"Booking.objects.filter(user__email={emails[0]!r}).latest('pk').pk")
    browsers[0].post(f'/bookings/{cancelled}/cancel/')
    assert db(f"Booking.objects.get(pk={cancelled}).status") == 'cancelled'
    ok('booking, foreign record denied, GET denied, admin issue/return and owner cancel through CSRF forms')
    new_email = f'smoke-renamed-{suffix}@example.test'
    row = next(row for row in original if row['email'] == emails[0])
    token = service_token()
    api(admin_api + '/users/' + row['profile__keycloak_id'], token=token, method='PUT', data={'email':new_email,'username':new_email}, expected=204)
    browsers[0].logout()
    browsers[0] = Browser(origin, keycloak)
    passwords[0] = browsers[0].login(new_email, passwords[0])
    assert db(f"User.objects.get(email={new_email!r}).pk") == row['id']
    assert db(f"str(User.objects.get(email={new_email!r}).profile.keycloak_id)") == row['profile__keycloak_id']
    assert db(f"Booking.objects.filter(user_id={row['id']}).count()") == 2
    emails[0] = new_email
    # Проверяем отзыв admin на отдельной тестовой учётке, seed admin сохраняется.
    second = next(row for row in original if row['email'] == emails[1])
    role = api(admin_api + '/roles/admin', token=token)
    mapping = admin_api + '/users/' + second['profile__keycloak_id'] + '/role-mappings/realm'
    api(mapping, token=token, method='POST', data=[role], expected=204)
    browsers[1].logout()
    browsers[1] = Browser(origin, keycloak)
    passwords[1] = browsers[1].login(emails[1], passwords[1])
    assert db(f"User.objects.get(email={emails[1]!r}).is_staff")
    api(mapping, token=token, method='DELETE', data=[role], expected=204)
    browsers[1].logout()
    browsers[1] = Browser(origin, keycloak)
    browsers[1].login(emails[1], passwords[1])
    assert not db(f"User.objects.get(email={emails[1]!r}).is_staff")
    browsers[1].request('/admin/', expected=403)
    ok('changed email keeps UUID, local ID and history; admin role revocation removes staff access')
    outage_email = f'smoke-outage-{suffix}@example.test'
    docker('stop','keycloak')
    admin.upload(f'email,first_name,last_name,role\n{outage_email},Outage,Test,user\n'.encode())
    wait_jobs([outage_email], expected='failed')
    docker('up','-d','--wait','--wait-timeout','180','keycloak')
    wait_jobs([outage_email])
    ok('CSV survives Keycloak outage and worker retries after recovery')
    for browser in browsers + [admin]:
        browser.logout()
    ok('POST + CSRF logout closes both Django session and Keycloak SSO')
    tracked_emails = emails + [outage_email, env['APP_ADMIN_EMAIL']]
    snapshot_expression = f"{{'users':list(User.objects.filter(email__in={tracked_emails!r}).order_by('pk').values('id','email','profile__keycloak_id')),'bookings':list(Booking.objects.filter(user__email__in={emails!r}).order_by('pk').values('id','status')),'equipment':Equipment.objects.count()}}"
    if args.restart:
        before = db(snapshot_expression)
        docker('down')
        docker('up','-d','--wait','--wait-timeout','300')
        assert db(snapshot_expression) == before
        fresh = Browser(origin, keycloak)
        fresh.login(env['APP_ADMIN_EMAIL'], admin_password)
        fresh.logout()
        ok('full down/up keeps database, UUIDs, booking history and admin login')
    deadline = time.monotonic() + 30
    while db("DjangoJob.objects.count()") != 2:
        assert time.monotonic() < deadline, 'Scheduler did not register two jobs'
        time.sleep(1)
    ok('one scheduler registered two jobs; complete demonstration passed')


if __name__ == '__main__':
    main()
