// Сессия хранится в HttpOnly cookie. CSRF запрашивается перед каждой записью,
// чтобы смена сессии в другой вкладке не оставляла устаревший токен.
export class ApiError extends Error {
  constructor(message, status, loginUrl, data = null) { super(message); this.status = status; this.loginUrl = loginUrl; this.data = data; }
}
export function loginURL(serverURL) {
  // Повторный вход должен сбросить просроченное подтверждение OIDC на сервере.
  const target = new URL('/accounts/login/?refresh=1', location.origin);
  try {
    const suggested = new URL(serverURL, location.origin);
    if (suggested.origin === location.origin && suggested.pathname === '/accounts/login/') {
      target.search = suggested.searchParams.get('refresh') === '1' ? '?refresh=1' : '';
    }
  } catch {}
  const current = location.pathname + location.search;
  const next = current.startsWith('/') && !current.startsWith('//') && !current.includes('\\') ? current : '/index.html';
  target.searchParams.set('next', next);
  return target.pathname + target.search;
}
export async function api(path, {method = 'GET', body, signal, cache} = {}) {
  const headers = {Accept: 'application/json'};
  if (!['GET', 'HEAD'].includes(method)) {
    const csrf = await api('/api/auth/csrf/');
    if (!csrf.csrf_token) throw new ApiError('Не удалось получить защитный токен. Обновите страницу.', 403);
    headers['X-CSRFToken'] = csrf.csrf_token;
    if (!(body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(body ?? {});
    }
  }
  let response;
  try { response = await fetch(path, {method, body, headers, signal, cache, credentials: 'include'}); }
  catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('Нет соединения с сервером. Проверьте подключение и повторите действие.', 0);
  }
  const data = response.status === 204 ? {} : await response.json().catch(() => null);
  if (!response.ok) { const error = new ApiError(data?.detail || (Array.isArray(data?.errors) ? data.errors.join('\n') : '') || data?.error || `Сервер вернул ошибку ${response.status}.`, response.status, response.status === 401 ? data?.login_url : undefined, data); error.serverMessage = Boolean(data?.detail || data?.error || data?.errors); throw error; }
  if (data === null) throw new ApiError('Сервер вернул неожиданный ответ. Повторите позже.', response.status);
  return data;
}
export function query(values) {
  const params = new URLSearchParams();
  for (const [k, v] of Object.entries(values)) {
    if (Array.isArray(v)) {
      for (const item of v) if (item !== '' && item != null) params.append(k, String(item));
    } else if (v !== '' && v != null) {
      params.append(k, String(v));
    }
  }
  return params.toString();
}
