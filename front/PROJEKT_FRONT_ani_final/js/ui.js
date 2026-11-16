import {api, loginURL} from './api.js';
export const $ = (selector, root = document) => root.querySelector(selector);
export const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const date = value => value ? new Date(value).toLocaleString('ru-RU') : 'Нет';
export const isAdmin = user => user?.role === 'admin';
export function message(target, text = '', error = false) {
  target.hidden = !text; target.classList.add('notice'); target.classList.toggle('error', error); target.textContent = text;
}
function offerLogin(error) {
  const href = loginURL(error.loginUrl);
  $('#login-link').href = href; $('#login-link').hidden = false;
  $('#logout').hidden = true; $('#admin-link').hidden = true;
  $('#session-label').textContent = 'Требуется вход';
  return href;
}
export function showError(target, error) {
  message(target, error.message, true);
  if (error.status === 401) {
    target.append(' ');
    const link = document.createElement('a'); link.href = offerLogin(error); link.textContent = 'Войти через Keycloak'; target.append(link);
  }
}
export function safeURL(url) {
  if (!url) return '';
  try { const parsed = new URL(url, location.origin); return ['http:', 'https:'].includes(parsed.protocol) ? parsed.href : ''; } catch { return ''; }
}
export function imageMarkup(url, title, className = 'card-img') {
  const safe = safeURL(url);
  return safe ? `<img class="${className}" src="${escape(safe)}" alt="${escape(title)}" loading="lazy">` : '<div class="image-placeholder">Фото пока нет</div>';
}
export async function session(required = false) {
  document.addEventListener('error', event => {
    if (event.target.tagName === 'IMG' && event.target.closest('.card, .gallery')) {
      const fallback = document.createElement('div'); fallback.className = 'image-placeholder'; fallback.textContent = 'Фото недоступно. Обновите страницу.'; event.target.replaceWith(fallback);
    }
  }, true);
  const theme = $('#themeToggle');
  let dark = false;
  try { dark = localStorage.getItem('theme') === 'dark'; } catch {}
  document.body.classList.toggle('dark-theme', dark);
  theme.onclick = () => { dark = !dark; document.body.classList.toggle('dark-theme', dark); try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch {} };
  $('#login-link').href = loginURL();
  try {
    const user = await api('/api/auth/me/');
    $('#session-label').textContent = user.email;
    $('#admin-link').hidden = !isAdmin(user); $('#logout').hidden = false;
    $('#logout').onclick = async () => {
      await action($('#logout'), $('#session-message'), async () => {
        const result = await api('/api/auth/logout/', {method:'POST'});
        const logoutURL = safeURL(result.logout_url);
        location.assign(logoutURL || '/index.html');
      });
    };
    return user;
  } catch (error) {
    $('#session-label').textContent = error.status === 401 ? 'Гость' : 'Вход не проверен';
    $('#login-link').hidden = false;
    if (error.status === 401) offerLogin(error);
    if (required || error.status !== 401) showError($('#session-message'), error);
    return null;
  }
}
export async function action(button, target, callback) {
  if (button.disabled) return;
  button.disabled = true; button.setAttribute('aria-busy', 'true');
  message(target, 'Отправка…');
  try { await callback(); } catch (error) { showError(target, error); }
  finally { button.disabled = false; button.removeAttribute('aria-busy'); }
}
export function dialog(title, html) {
  const element = $('#detail-dialog');
  element.innerHTML = `<button type="button" class="dialog-close" aria-label="Закрыть">×</button><h2 id="dialog-title">${escape(title)}</h2>${html}`;
  $('.dialog-close', element).onclick = () => element.close();
  if (!element.open) element.showModal();
  return element;
}
export function profile(user) {
  $('#profile-card').innerHTML = `<h2>${escape([user.first_name, user.last_name].filter(Boolean).join(' ') || user.email)}</h2><p>${escape(user.email)}</p><p>${isAdmin(user) ? 'Администратор' : 'Пользователь'} · ${escape(user.group_name || 'Группа не указана')}</p>${user.is_blocked ? `<p class="notice error">Бронирование заблокировано: ${escape(user.blocked_reason || 'Обратитесь на кафедру')}</p>` : ''}`;
}
export function options(items) { return items.map(([value,label]) => `<option value="${escape(value)}">${escape(label)}</option>`).join(''); }
export const loanStatuses = [['','Все статусы'],['reserved','Ожидает выдачи'],['issued','На руках'],['overdue','Просрочено'],['returned','Возвращено'],['cancelled','Отменено']];
export const requestStatuses = [['','Все статусы'],['pending','На рассмотрении'],['approved','Одобрено'],['in_progress','В работе'],['completed','Завершено'],['rejected','Отклонено']];
export const conditions = [['ok','Исправно'],['damaged_case','Повреждён корпус'],['broken','Неисправно'],['lost','Утеряно']];
export function loanCard(loan) {
  return `<div class="card-top"><strong>${escape(loan.status_display || loan.status)}</strong><span>№ ${escape(loan.id)}</span></div><h3>${escape(loan.item_name)}</h3><p>${loan.serial_num ? `Инв. № ${escape(loan.serial_num)}` : `Количество: ${escape(loan.quantity)}`}</p><p>${escape(date(loan.start_time))} -> ${escape(date(loan.due_time))}</p>${loan.user ? `<p>${escape(loan.user.email)} · ${escape(loan.user.group_name)}</p>` : ''}<p>Выдано: ${escape(date(loan.actual_issued_at))}<br>Возвращено: ${escape(date(loan.returned_at))}</p>`;
}

export const occupancy = item => item.occupancy_display || ({available:'Свободно',reserved:'Забронировано сейчас',issued:'Выдано на руки',overdue:'Возврат просрочен'}[item.occupancy]) || item.status_display || item.status;
export const technical = item => ({available:'В эксплуатации',repair:'На ремонте',blacklist:'Списано'}[item.technical_status]) || item.condition_display || item.condition;
