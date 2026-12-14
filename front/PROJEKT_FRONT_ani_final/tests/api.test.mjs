import {readFile} from 'node:fs/promises';
import test from 'node:test';
import assert from 'node:assert/strict';
const source = await readFile(new URL('../js/api.js', import.meta.url), 'utf8');
const {api, ApiError, loginURL, query} = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`);
test('запись получает CSRF и отправляет cookie, JSON; DELETE допускает пустой 204', async () => {
  const calls = [];
  globalThis.fetch = async (url, options) => {
    calls.push({url, ...options});
    return url.endsWith('/csrf/') ? Response.json({csrf_token:'csrf-test'}) : new Response(null, {status:204});
  };
  assert.deepEqual(await api('/api/equipment/1/images/2/', {method:'DELETE'}), {});
  assert.equal(calls[0].url, '/api/auth/csrf/');
  assert.equal(calls[1].headers['X-CSRFToken'], 'csrf-test');
  assert.equal(calls[1].credentials, 'include');
  assert.equal(calls[1].body, '{}');
});
test('multipart сохраняет boundary браузера и добавляет CSRF', async () => {
  const body = new FormData(); body.append('file', 'test');
  globalThis.fetch = async (url, options) => {
    if (url.endsWith('/csrf/')) return Response.json({csrf_token:'csrf-test'});
    assert.equal(options.body, body);
    assert.equal(options.headers['Content-Type'], undefined);
    assert.equal(options.headers['X-CSRFToken'], 'csrf-test');
    return Response.json({id:1}, {status:201});
  };
  assert.equal((await api('/api/equipment/1/images/', {method:'POST', body})).id, 1);
});
test('ошибки сервера, истёкшая сессия и HTML не становятся успешным результатом', async () => {
  globalThis.fetch = async () => Response.json({detail:'Требуется вход',login_url:'/accounts/login/?refresh=1'}, {status:401});
  await assert.rejects(api('/api/auth/me/'), e => e instanceof ApiError && e.status === 401 && e.message === 'Требуется вход' && e.loginUrl === '/accounts/login/?refresh=1' && e.serverMessage === true);
  globalThis.fetch = async () => new Response('<html>Bad gateway</html>', {status:502});
  await assert.rejects(api('/api/equipment/'), e => e.status === 502);
  globalThis.fetch = async () => new Response('<html>Login page</html>');
  await assert.rejects(api('/api/auth/me/'), /неожиданный ответ/);
});
test('ошибка CSRF не отправляет изменяющий запрос', async () => {
  let calls = 0;
  globalThis.fetch = async () => { calls++; return Response.json({detail:'Ошибка CSRF'}, {status:403}); };
  await assert.rejects(api('/api/bookings/', {method:'POST',body:{equipment_id:1}}), e => e.status === 403);
  assert.equal(calls, 1);
});

test('повторный вход сохраняет refresh и безопасный next, отклоняет посторонние endpoints', () => {
  globalThis.location = {origin:'https://gstu.example',pathname:'/profile.html',search:'?status=issued&search=Плата'};
  const expected = '/profile.html?status=issued&search=Плата';
  for (const endpoint of [undefined, '/accounts/login/?refresh=1&next=https://other.example', 'https://other.example/accounts/login/?refresh=1', '//other.example/', 'javascript:alert(1)', '/accounts/logout/', '/oidc/authenticate/']) {
    const url = new URL(loginURL(endpoint), location.origin);
    assert.equal(url.origin, location.origin);
    assert.equal(url.pathname, '/accounts/login/');
    assert.equal(url.searchParams.get('refresh'), '1');
    assert.equal(url.searchParams.get('next'), expected);
  }
  assert.equal(new URL(loginURL('/accounts/login/'), location.origin).searchParams.has('refresh'), false);
  location.pathname = '//other.example/path'; location.search = '';
  assert.equal(new URL(loginURL(), location.origin).searchParams.get('next'), '/index.html');
  delete globalThis.location;
});

test('проверка блокировки явно обходит HTTP-кеш и сохраняет cookie сессии', async () => {
  globalThis.fetch = async (url, options) => {
    assert.equal(url, '/api/auth/me/');
    assert.equal(options.cache, 'no-store');
    assert.equal(options.credentials, 'include');
    return Response.json({is_blocked:true,blocked_reason:'Причина API'});
  };
  assert.equal((await api('/api/auth/me/',{cache:'no-store'})).is_blocked,true);
});

test('query сериализует массивы и пропускает пустые значения, а ApiError сохраняет data', async () => {
  assert.equal(query({category_id: ['1', '2'], status: ['available', ''], search: ''}), 'category_id=1&category_id=2&status=available');
  globalThis.fetch = async (url) => url.endsWith('/csrf/')
    ? Response.json({csrf_token:'csrf-test'})
    : Response.json({detail:'Заблокирован', code:'USER_BLOCKED', overdue_loans:[{booking_id:5}]}, {status:400});
  await assert.rejects(
    api('/api/bookings/', {method:'POST', body:{equipment_id:1}}),
    e => e instanceof ApiError && e.status === 400 && e.data?.code === 'USER_BLOCKED' && e.data.overdue_loans.length === 1
  );
});
