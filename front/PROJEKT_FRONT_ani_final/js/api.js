// Сессия хранится в HttpOnly cookie. CSRF запрашивается перед каждой записью,
// чтобы смена сессии в другой вкладке не оставляла устаревший токен.
export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}
export function loginURL() {
  return `/oidc/authenticate/?next=${encodeURIComponent(location.pathname + location.search)}`;
}
export async function api(path, {method = 'GET', body, signal} = {}) {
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
  try { response = await fetch(path, {method, body, headers, signal, credentials: 'include'}); }
  catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('Нет соединения с сервером. Проверьте подключение и повторите действие.', 0);
  }
  const data = response.status === 204 ? {} : await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(data?.detail || (Array.isArray(data?.errors) ? data.errors.join('\n') : '') || data?.error || `Сервер вернул ошибку ${response.status}.`, response.status);
  if (data === null) throw new ApiError('Сервер вернул неожиданный ответ. Повторите позже.', response.status);
  return data;
}
export function query(values) {
  return new URLSearchParams(Object.entries(values).filter(([,v]) => v !== '' && v != null)).toString();
}
