import {readFile} from 'node:fs/promises';
import test from 'node:test';
import assert from 'node:assert/strict';
const source = await readFile(new URL('../js/api.js', import.meta.url), 'utf8');
const {api, ApiError} = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`);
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
  globalThis.fetch = async () => Response.json({detail:'Требуется вход'}, {status:401});
  await assert.rejects(api('/api/auth/me/'), e => e instanceof ApiError && e.status === 401 && e.message === 'Требуется вход');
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
