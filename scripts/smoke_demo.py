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
import struct
import subprocess
import time
import zlib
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

    def request(self, path, *, data=None, headers=None, method=None, expected=200, raw=False):
        url = path if path.startswith('http') else self.origin + path
        try:
            with self.opener.open(Request(url, data=data, headers=headers or {}, method=method), timeout=25) as response:
                assert response.status == expected, f'Browser HTTP {response.status}, expected {expected}'
                body = response.read()
                return response.geturl(), body if raw else body.decode()
        except HTTPError as error:
            if error.code == expected:
                body = error.read()
                return error.geturl(), body if raw else body.decode()
            raise RuntimeError(f'Browser {urlsplit(url).path}: HTTP {error.code}') from None

    def login(self, email, password):
        _, html = self.request('/oidc/authenticate/?next=/profile.html')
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
        assert urlsplit(url).path == '/profile.html', 'OIDC did not reach frontend profile'
        return password

    def json(self, path, *, data=None, method='GET', expected=200):
        headers = {'Referer': self.origin + '/'}
        body = None
        if method not in ('GET', 'HEAD'):
            headers['X-CSRFToken'] = self.json('/api/auth/csrf/')['csrf_token']
        if data is not None:
            body = json.dumps(data).encode()
            headers['Content-Type'] = 'application/json'
        _, text = self.request(path, data=body, headers=headers, method=method, expected=expected)
        return json.loads(text) if text else None

    def multipart(self, path, field, filename, content, content_type, *, fields=None, expected=201):
        boundary = secrets.token_hex(20)
        body = bytearray()
        for name, value in (fields or {}).items():
            body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\nContent-Type: {content_type}\r\n\r\n'.encode())
        body.extend(content)
        body.extend(f'\r\n--{boundary}--\r\n'.encode())
        csrf = self.json('/api/auth/csrf/')['csrf_token']
        _, text = self.request(path, data=bytes(body), headers={
            'Content-Type': 'multipart/form-data; boundary=' + boundary,
            'X-CSRFToken': csrf, 'Referer': self.origin + '/',
        }, expected=expected)
        return json.loads(text) if text else None

    def logout(self):
        result = self.json('/api/auth/logout/', method='POST', data={})
        self.request(result['logout_url'])
        self.json('/api/auth/me/', expected=401)
        _, html = self.request('/oidc/authenticate/?next=/profile.html')
        assert any(form['id'] == 'kc-form-login' for form in Forms.parse(html)), 'Keycloak SSO still active'



def image_fixture():
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', 1, 1, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\x00\x20\x80\xc0\xff')) + chunk(b'IEND', b'')


def document_fixture():
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
               b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
               b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Contents 4 0 R >>',
               b'<< /Length 0 >>\nstream\n\nendstream']
    data, offsets = bytearray(b'%PDF-1.4\n'), [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(str(i).encode() + b' 0 obj\n' + obj + b'\nendobj\n')
    offset = len(data)
    data.extend(b'xref\n0 5\n0000000000 65535 f \n')
    for pos in offsets[1:]:
        data.extend(f'{pos:010d} 00000 n \n'.encode())
    data.extend(f'trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n{offset}\n%%EOF\n'.encode())
    return bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', type=Path, default=ROOT / '.env')
    parser.add_argument('--restart', action='store_true', help='Проверить down/up с сохранением volume')
    parser.add_argument('--reset-demo-admin', action='store_true', help='Повторная проверка: вернуть временный пароль admin в изолированном стенде')
    parser.add_argument('--credentials-file', type=Path, help='Сохранить пароль тестового admin вне проекта для ручной проверки (0600)')
    args = parser.parse_args()
    env = dict(line.split('=', 1) for line in args.env_file.read_text(encoding='utf-8').splitlines() if line and not line.startswith('#') and '=' in line)
    project = env['COMPOSE_PROJECT_NAME']
    assert project.startswith(('gstu-demo-verify-', 'gstu-demo-integration-')), 'Smoke creates data: use an isolated gstu-demo-verify-* project'
    origin, keycloak = env['APP_ORIGIN'], env['KEYCLOAK_SERVER_URL']
    assert urlsplit(origin).hostname == 'localhost' and urlsplit(keycloak).hostname == 'localhost'
    compose = ['docker', 'compose', '--env-file', str(args.env_file.resolve())]

    def docker(*command, expected=0):
        result = subprocess.run(compose + list(command), cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        if result.returncode != expected:
            raise RuntimeError('Docker command failed: ' + command[0] + f' (exit {result.returncode})')
        return result.stdout.strip()

    def db(expression):
        code = 'import json; from django.contrib.auth import get_user_model; from bookings.models import LoanJournal; from equipment.models import Equipment, InventoryBatch; from keycloak_sync.models import SyncJob; from django_apscheduler.models import DjangoJob; from django.utils import timezone; User=get_user_model(); print(json.dumps(' + expression + ',default=str))'
        return json.loads(docker('exec', '-T', 'web', 'python', 'manage.py', 'shell', '-v', '0', '-c', code).splitlines()[-1])

    def wait_jobs(emails, expected='synced'):
        deadline = time.monotonic() + 150
        while time.monotonic() < deadline:
            rows = db(f"list(SyncJob.objects.filter(user__email__in={emails!r}).values('state','attempts','last_error','next_retry'))")
            if len(rows) == len(emails) and all(row['state'] == expected for row in rows):
                return rows
            if expected == 'synced' and any(row['state'] == 'failed' and row['next_retry'] is None for row in rows):
                raise RuntimeError('CSV job requires manual verification')
            time.sleep(1)
        raise RuntimeError('Timed out waiting for CSV jobs')

    running = set(docker('ps', '--status', 'running', '--services').splitlines())
    assert {'db', 'keycloak', 'minio', 'frontend', 'web', 'worker', 'scheduler'} <= running
    assert api(origin + '/health/')['status'] == 'ok'
    docker('exec', '-T', 'web', 'python', 'manage.py', 'check')
    anon = Browser(origin, keycloak)
    for page in ('/', '/profile.html', '/admin.html'):
        assert '<html' in anon.request(page)[1].lower()
    anon.json('/api/auth/me/', expected=401)
    catalog = anon.json('/api/equipment/')
    assert len(catalog) >= 3 and len({row['serial_num'] for row in catalog}) == len(catalog)
    app_db = docker('exec', '-T', 'db', 'psql', '-U', 'gstu_app', '-d', 'gstu', '-Atc', 'SELECT current_database(),current_user,current_schema()')
    assert app_db == 'gstu|gstu_app|app'
    docker('exec', '-T', 'db', 'psql', '-U', 'gstu_app', '-d', 'gstu', '-c', 'SELECT count(*) FROM keycloak.user_entity', expected=1)
    docker('exec', '-T', 'db', 'psql', '-U', 'gstu_keycloak', '-d', 'gstu', '-c', 'SELECT count(*) FROM app.users', expected=1)
    ok('all components, frontend pages, public catalog, UUID schema and database isolation')

    base, admin_api = keycloak + '/realms/gstu', keycloak + '/admin/realms/gstu'
    def service_token():
        return api(base + '/protocol/openid-connect/token', method='POST', form=True, data={'grant_type':'client_credentials', 'client_id':'gstu-provisioner', 'client_secret':env['KEYCLOAK_SERVICE_CLIENT_SECRET']})['access_token']
    token = service_token()
    api(admin_api, token=token, method='PUT', data={}, expected=403)
    if args.reset_demo_admin:
        remote = api(admin_api + '/users?' + urlencode({'email':env['APP_ADMIN_EMAIL'], 'exact':'true'}), token=token)
        assert len(remote) == 1
        api(admin_api + '/users/' + remote[0]['id'] + '/reset-password', token=token, method='PUT', data={'type':'password', 'value':env['APP_ADMIN_PASSWORD'], 'temporary':True}, expected=204)
    admin = Browser(origin, keycloak)
    admin_password = admin.login(env['APP_ADMIN_EMAIL'], env['APP_ADMIN_PASSWORD'])
    assert admin.json('/api/auth/me/')['role'] == 'admin'
    if args.credentials_file:
        target = args.credentials_file.resolve()
        assert not target.is_relative_to(ROOT.resolve()), 'Store manual credentials outside the project'
        with target.open('w', encoding='utf-8') as output:
            target.chmod(0o600)
            json.dump({'origin':origin, 'email':env['APP_ADMIN_EMAIL'], 'password':admin_password}, output)
    _, html = admin.request('/admin/')
    assert 'администрирование' in html.lower() or 'site administration' in html.lower()
    css = re.search(r'href="(/static/[^\"]+\.css)"', html)
    assert css and len(admin.request(css.group(1))[1]) > 100
    ok('real Keycloak email login, password change, admin SSO and restricted service account')

    suffix = secrets.token_hex(6)
    emails = [f'smoke-user-{suffix}@example.test', f'smoke-second-{suffix}@example.test']
    csv_data = ('email,first_name,last_name,role,group_name\n' + ''.join(f'{email},Demo,User,user,IT-{index}\n' for index,email in enumerate(emails))).encode()
    report = admin.multipart('/api/manage/users/import/', 'csv_file', 'smoke.csv', csv_data, 'text/csv', expected=200)
    assert report['success']
    wait_jobs(emails)
    original = db(f"list(User.objects.filter(email__in={emails!r}).order_by('email').values('id','email','keycloak_id'))")
    assert len(original) == 2
    for row in original:
        remote = api(admin_api + '/users/' + row['keycloak_id'], token=service_token())
        assert remote['firstName'] == 'Demo' and remote['lastName'] == 'User'
        assert remote.get('attributes', {}).get('group_name') == ['IT-' + str(emails.index(row['email']))]
    admin.multipart('/api/manage/users/import/', 'csv_file', 'smoke.csv', csv_data, 'text/csv', expected=200)
    wait_jobs(emails)
    assert db(f"list(User.objects.filter(email__in={emails!r}).order_by('email').values('id','email','keycloak_id'))") == original
    users, passwords = [], []
    for email in emails:
        password = docker('exec', '-T', 'web', 'python', 'manage.py', 'set_initial_password', '--email', email).splitlines()[-1]
        browser = Browser(origin, keycloak)
        passwords.append(browser.login(email, password))
        browser.json('/api/manage/loans/', expected=403)
        users.append(browser)
    ok('real CSV API, durable worker, names/groups, repeat import and ordinary user login')

    user, other = users
    tomorrow = db('(timezone.localdate()+__import__("datetime").timedelta(days=1)).isoformat()')
    following_day = db('(timezone.localdate()+__import__("datetime").timedelta(days=2)).isoformat()')
    available = [row for row in admin.json('/api/equipment/') if row['is_available']]
    assert len(available) >= 3
    eq_id = available[0]['id']
    def reserve(browser, equipment, day=tomorrow, expected=201, quantity=1):
        return browser.json('/api/bookings/', method='POST', data={'equipment_id':equipment, 'start_time':day, 'due_time':day, 'quantity':quantity}, expected=expected)
    first = reserve(user, eq_id)['booking']['id']
    reserve(other, eq_id, expected=400)
    future = reserve(other, eq_id, following_day)['booking']['id']
    admin.json(f'/api/manage/loans/{first}/issue/', method='POST', data={'condition_on_issue':'ok'})
    state = anon.json(f'/api/equipment/{eq_id}/')
    assert state['status'] == 'issued' or state.get('occupancy') == 'issued'
    admin.json(f'/api/manage/loans/{future}/issue/', method='POST', data={'condition_on_issue':'ok'}, expected=400)
    user.request(f'/api/manage/loans/{first}/return/', expected=405)
    other.json(f'/api/bookings/{first}/cancel/', method='POST', data={}, expected=403)
    user.json(f'/api/manage/loans/{first}/return/', method='POST', data={'condition_on_return':'ok'}, expected=403)
    admin.json(f'/api/manage/loans/{first}/return/', method='POST', data={'condition_on_return':'ok'})
    other.json(f'/api/bookings/{future}/cancel/', method='POST', data={})
    user_id = user.json('/api/auth/me/')['id']
    pending = reserve(user, eq_id)['booking']['id']
    admin.json(f'/api/manage/users/{user_id}/block/', method='POST', data={'is_blocked':True, 'blocked_reason':'Smoke verification'})
    user.json(f'/api/bookings/{pending}/cancel/', method='POST', data={})
    reserve(user, eq_id, expected=400)
    admin.json(f'/api/manage/users/{user_id}/block/', method='POST', data={'is_blocked':False})
    held = [reserve(user, row['id'])['booking']['id'] for row in available[:2]]
    reserve(user, available[2]['id'], expected=400)
    for pk in held:
        user.json(f'/api/bookings/{pk}/cancel/', method='POST', data={})
    _, csrf_error = user.request('/api/bookings/', data=b'{}', headers={'Content-Type':'application/json'}, expected=403)
    assert json.loads(csrf_error)['error']
    reserve(user, eq_id, expected=400, quantity=5)
    events = admin.json('/api/manage/events/')
    assert any(row.get('loan_id') == first for row in events)
    stats = admin.json('/api/manage/stats/')
    assert stats['counters']['total_bookings'] >= 4
    ok('booking, occupied catalog, single physical issue, return, cancel, blocking, limits, CSRF and audit')

    batches = user.json('/api/batches/')
    batch = next(row for row in batches if row['available_quantity'] >= 2)
    batch_loan = user.json('/api/bookings/', method='POST', data={'inventory_batch_id':batch['id'], 'quantity':2, 'start_time':tomorrow, 'due_time':tomorrow}, expected=201)['booking']['id']
    assert next(row for row in user.json('/api/batches/') if row['id'] == batch['id'])['available_quantity'] == batch['available_quantity'] - 2
    admin.json(f'/api/manage/loans/{batch_loan}/issue/', method='POST', data={'condition_on_issue':'ok'})
    admin.json(f'/api/manage/loans/{batch_loan}/return/', method='POST', data={'condition_on_return':'ok'})
    assert next(row for row in user.json('/api/batches/') if row['id'] == batch['id'])['available_quantity'] == batch['available_quantity']
    request = user.json('/api/requests/', method='POST', data={'request_type':'new', 'requested_item_name':'Smoke equipment', 'description':'Demonstration request'}, expected=201)['request']['id']
    admin.json(f'/api/requests/{request}/resolve/', method='POST', data={'status':'approved', 'admin_comment':'Smoke approved'})
    admin.json(f'/api/requests/{request}/resolve/', method='POST', data={'status':'completed', 'admin_comment':'Smoke completed'})
    ok('batch quantity reservation/return and request processing through API')

    image = admin.multipart(f'/api/equipment/{eq_id}/images/', 'file', 'smoke.png', image_fixture(), 'image/png')
    assert image['id'] and image['is_main']
    assert anon.request(image['image_url'], raw=True)[1].startswith(b'\x89PNG')
    document = admin.multipart(f'/api/equipment/{eq_id}/documents/', 'file', 'smoke.pdf', document_fixture(), 'application/pdf', fields={'title':'Smoke PDF'})
    assert anon.request(document['file_url'], raw=True)[1].startswith(b'%PDF')
    user.multipart(f'/api/equipment/{eq_id}/images/', 'file', 'forbidden.png', image_fixture(), 'image/png', expected=403)
    admin.multipart(f'/api/equipment/{eq_id}/images/', 'file', 'invalid.png', b'not an image', 'image/png', expected=400)
    assert anon.json(f'/api/equipment/{eq_id}/')['main_image_url']
    ok('real S3 image and PDF upload, signed browser URLs, catalog photo and upload restrictions')

    token = service_token()
    old_user = next(row for row in original if row['email'] == emails[0])
    renamed = f'smoke-renamed-{suffix}@example.test'
    api(admin_api + '/users/' + old_user['keycloak_id'], token=token, method='PUT', data={'email':renamed, 'username':renamed}, expected=204)
    user.logout()
    user = Browser(origin, keycloak)
    passwords[0] = user.login(renamed, passwords[0])
    me = user.json('/api/auth/me/')
    assert me['id'] == old_user['id'] and me['keycloak_id'] == old_user['keycloak_id']
    assert user.json('/api/bookings/')
    emails[0] = renamed
    second = next(row for row in original if row['email'] == emails[1])
    role = api(admin_api + '/roles/admin', token=token)
    mapping = admin_api + '/users/' + second['keycloak_id'] + '/role-mappings/realm'
    api(mapping, token=token, method='POST', data=[role], expected=204)
    other.logout()
    other = Browser(origin, keycloak)
    passwords[1] = other.login(emails[1], passwords[1])
    assert other.json('/api/auth/me/')['role'] == 'admin'
    api(mapping, token=token, method='DELETE', data=[role], expected=204)
    other.logout()
    other = Browser(origin, keycloak)
    other.login(emails[1], passwords[1])
    assert other.json('/api/auth/me/')['role'] == 'user'
    other.json('/api/manage/loans/', expected=403)
    ok('email change preserves UUID/history and revoked admin loses API access')

    outage_email = f'smoke-outage-{suffix}@example.test'
    admin.logout()
    admin = Browser(origin, keycloak)
    admin.login(env['APP_ADMIN_EMAIL'], admin_password)
    docker('stop', 'keycloak')
    try:
        admin.multipart('/api/manage/users/import/', 'csv_file', 'outage.csv', f'email,first_name,last_name,role\n{outage_email},Outage,Test,user\n'.encode(), 'text/csv', expected=200)
        wait_jobs([outage_email], expected='failed')
    finally:
        docker('up', '-d', '--wait', '--wait-timeout', '180', 'keycloak')
    wait_jobs([outage_email])
    ok('CSV survives Keycloak outage and worker recovers automatically')

    tracked_emails = emails + [outage_email, env['APP_ADMIN_EMAIL']]
    snapshot_expression = f"{{'users':list(User.objects.filter(email__in={tracked_emails!r}).order_by('pk').values('id','email','keycloak_id')),'loans':list(LoanJournal.objects.filter(user__email__in={emails!r}).order_by('pk').values('id','status')),'equipment':Equipment.objects.count()}}"
    if args.restart:
        before = db(snapshot_expression)
        docker('down')
        docker('up', '-d', '--wait', '--wait-timeout', '300')
        assert db(snapshot_expression) == before
        admin = Browser(origin, keycloak)
        admin.login(env['APP_ADMIN_EMAIL'], admin_password)
        assert anon.request(anon.json(f'/api/equipment/{eq_id}/images/')[0]['image_url'], raw=True)[1].startswith(b'\x89PNG')
        ok('full down/up preserves users, UUIDs, history, admin login and S3 objects')
    admin.json(f'/api/equipment/{eq_id}/images/{image["id"]}/', method='DELETE', expected=204)
    admin.json(f'/api/equipment/{eq_id}/documents/{document["id"]}/', method='DELETE', expected=204)
    assert not any(row['id'] == image['id'] for row in anon.json(f'/api/equipment/{eq_id}/images/'))
    if args.restart:
        users = [Browser(origin, keycloak), Browser(origin, keycloak)]
        for browser, email, password in zip(users, emails, passwords):
            browser.login(email, password)
        user, other = users
    for browser in (user, other):
        browser.logout()
    admin.logout()
    ok('media deletion and POST+CSRF logout close Django and Keycloak sessions')
    assert db('DjangoJob.objects.count()') == 2
    ok('one scheduler, two jobs; complete demonstration passed')


if __name__ == '__main__':
    main()
