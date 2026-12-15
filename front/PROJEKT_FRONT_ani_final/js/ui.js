import {t, tr, setText, rawText, initLanguage, translatePage, currentLanguage} from './i18n.js';
import {api, loginURL} from './api.js';
export const $ = (selector, root = document) => root.querySelector(selector);
export const escape = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const date = value => value ? new Date(value).toLocaleString(currentLanguage()) : t('Нет');
export const dateMarkup = value => value ? `<time data-i18n-date datetime="${escape(value)}">${escape(date(value))}</time>` : tr('Нет');
export const isAdmin = user => user?.role === 'admin';
export function message(target, text = '', error = false, params = {}, raw = false) {
  target.hidden = !text; target.classList.add('notice'); target.classList.toggle('error', error);
  target.replaceChildren(); const label = document.createElement('span');
  if(raw) rawText(label,text); else setText(label,text,params);
  target.append(label);
}
function offerLogin(error) {
  const href = loginURL(error.loginUrl);
  $('#login-link').href = href; $('#login-link').hidden = false;
  $('#logout').hidden = true; $('#admin-link').hidden = true;
  if ($('#profile-link')) $('#profile-link').hidden = true;
  setText($('#session-label'), 'Требуется вход');
  return href;
}
export function showError(target, error) {
  message(target, error.message, true, {}, error.serverMessage === true);
  if (error.status === 401) {
    target.append(' ');
    const link = document.createElement('a'); link.href = offerLogin(error); setText(link, 'Войти через Keycloak'); target.append(link);
  }
}
export function safeURL(url) {
  if (!url) return '';
  try { const parsed = new URL(url, location.origin); return ['http:', 'https:'].includes(parsed.protocol) ? parsed.href : ''; } catch { return ''; }
}
export function imageMarkup(url, title, className = 'card-img') {
  const safe = safeURL(url);
  return safe ? `<img class="${className}" src="${escape(safe)}" alt="${escape(title)}" loading="lazy">` : '<div class="image-placeholder"><span data-i18n="Фото пока нет">Фото пока нет</span></div>';
}
export async function session(required = false) {
  initLanguage();
  document.addEventListener('error', event => {
    if (event.target.tagName === 'IMG' && event.target.closest('.card, .gallery, .viewer, .booking-item-info')) {
      const fallback = document.createElement('div'); fallback.className = 'image-placeholder'; setText(fallback, 'Фото недоступно. Обновите страницу.'); event.target.replaceWith(fallback);
    }
  }, true);
  const theme = $('#themeToggle');
  let dark = false;
  try { dark = localStorage.getItem('theme') === 'dark'; } catch {}
  const applyTheme = () => { document.body.classList.toggle('dark-theme', dark); theme.classList.toggle('dark',dark); theme.setAttribute('aria-pressed',String(dark)); };
  applyTheme();
  theme.onclick = () => { dark = !dark; applyTheme(); try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch {} };
  $('#login-link').href = loginURL();
  try {
    const user = await api('/api/auth/me/');
    rawText($('#session-label'), user.first_name || user.email);
    $('#session-label').title=user.email; $('#session-avatar').textContent=initials(user);
    $('#admin-link').hidden = !isAdmin(user); $('#logout').hidden = false;
    if ($('#profile-link')) $('#profile-link').hidden = false;
    $('#logout').onclick = async () => {
      await action($('#logout'), $('#session-message'), async () => {
        const result = await api('/api/auth/logout/', {method:'POST'});
        const logoutURL = safeURL(result.logout_url);
        location.assign(logoutURL || '/index.html');
      });
    };
    return user;
  } catch (error) {
    setText($('#session-label'),error.status === 401 ? 'Гость' : 'Вход не проверен');
    $('#login-link').hidden = false;
    if ($('#profile-link')) $('#profile-link').hidden = true;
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
// Клик по backdrop закрывает окно; перетаскивание из содержимого не закрывает.
export function closeOnBackdrop(element, close = () => element.close()) {
  let startedOutside = false;
  const outside = event => {
    const rect = element.getBoundingClientRect();
    return event.target === element && (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom);
  };
  element.onpointerdown = event => { startedOutside = outside(event); };
  element.onclick = event => { if (startedOutside && outside(event)) close(); startedOutside = false; };
}
export function dialog(title, html, translateTitle = true) {
  const element = $('#detail-dialog');
  element.innerHTML = `<header><div class="breadcrumb">${tr('Каталог')}</div><h1 id="dialog-title">${translateTitle ? tr(title) : escape(title)}</h1><button type="button" class="close dialog-close" data-i18n-label="Закрыть">×</button></header>${html}`;
  $('.dialog-close', element).onclick = () => element.close();
  closeOnBackdrop(element);
  translatePage(element);
  if (!element.open) element.showModal();
  return element;
}
const initials = user => ([user.first_name, user.last_name].filter(Boolean).map(name=>name[0]).join('') || user.email?.slice(0,2) || '?').toUpperCase();
export function profile(user) {
  $('#profile-card').innerHTML = `<span class="avatar-large-fallback" aria-hidden="true">${escape(initials(user))}</span><h2 class="${user.first_name || user.last_name ? '' : 'account-email-name'}">${escape([user.first_name, user.last_name].filter(Boolean).join(' ') || user.email)}</h2><p>${escape(user.email)}</p><p>${tr(isAdmin(user) ? 'Администратор' : 'Пользователь')} · ${user.group_name ? escape(user.group_name) : tr('Группа не указана')}</p>${user.is_blocked ? `<p class="notice error">${tr('Бронирование заблокировано')}: ${user.blocked_reason ? escape(user.blocked_reason) : tr('Обратитесь на кафедру')}</p>` : ''}`;
}
export function options(items) { return items.map(([value,label]) => `<option value="${escape(value)}" data-i18n="${escape(label)}">${escape(label)}</option>`).join(''); }
export function readForm(form) {
  const data = new FormData(form), out = {};
  for (const [key, value] of data.entries()) {
    if (Object.prototype.hasOwnProperty.call(out, key)) {
      if (Array.isArray(out[key])) out[key].push(value); else out[key] = [out[key], value];
    } else out[key] = value;
  }
  return out;
}
let multiFilterBound = false;
export function renderMultiFilter(container, {name, emptyLabel, items, rawLabels = false}) {
  if (!multiFilterBound) {
    multiFilterBound = true;
    document.addEventListener('click', event => {
      document.querySelectorAll('details.multi-filter[open]').forEach(el => { if (!el.contains(event.target)) el.open = false; });
    });
  }
  const previous = new Set([...container.querySelectorAll(`input[name="${name}"]:checked`)].map(i => i.value));
  container.innerHTML = `<details class="multi-filter"><summary class="multi-filter-summary"></summary><div class="multi-filter-menu">${items.map(([value, label]) => `<label class="multi-filter-option"><input type="checkbox" name="${escape(name)}" value="${escape(value)}"${previous.has(String(value)) ? ' checked' : ''}><span>${rawLabels ? escape(label) : tr(label)}</span></label>`).join('')}</div></details>`;
  const details = $('.multi-filter', container), summary = $('.multi-filter-summary', details);
  const updateSummary = () => {
    const checked = [...details.querySelectorAll('input:checked')];
    if (!checked.length) setText(summary, emptyLabel);
    else if (checked.length === 1) {
      const label = items.find(([v]) => String(v) === checked[0].value)?.[1] ?? checked[0].value;
      if (rawLabels) rawText(summary, label); else setText(summary, label);
    } else setText(summary, 'Выбрано: {count}', {count: checked.length});
  };
  details.onchange = updateSummary;
  document.addEventListener('languagechange', () => { if (details.isConnected) updateSummary(); });
  updateSummary();
  return details;
}
export const loanStatuses = [['','Все статусы'],['reserved','Ожидает выдачи'],['issued','На руках'],['overdue','Просрочено'],['returned','Возвращено'],['cancelled','Отменено']];
export const requestStatuses = [['','Все статусы'],['pending','На рассмотрении'],['approved','Одобрено'],['in_progress','В работе'],['completed','Завершено'],['rejected','Отклонено']];
export const requestTypes = [['new','Закупка'],['repair','Ремонт']];
export const equipmentStatuses = [['available','Свободно'],['reserved','Забронировано'],['issued','Выдано'],['repair','Ремонт'],['blacklist','Списано']];
export const adminEquipmentStatuses = [['available','В эксплуатации'],['repair','На ремонте'],['blacklist','Списано']];
export const conditions = [['ok','Исправно'],['damaged_case','Повреждён корпус'],['broken','Неисправно'],['lost','Утеряно']];
const stateClasses = {
  active: 'active', approved: 'approved', available: 'available', blocked: 'blocked',
  broken: 'broken', cancelled: 'cancelled', completed: 'completed', damaged_case: 'damaged-case',
  failed: 'failed', in_progress: 'in-progress', issued: 'issued', lost: 'lost',
  maintenance: 'maintenance',
  ok: 'ok', overdue: 'overdue', pending: 'pending', repair: 'repair', rejected: 'rejected',
  reserved: 'reserved', returned: 'returned', blacklist: 'blacklist', written_off: 'written-off',
};
export const stateLabel = (value, label) => {
  const state = Object.prototype.hasOwnProperty.call(stateClasses, value) ? stateClasses[value] : 'unknown';
  return `<span class="state-label state-${state}">${label}</span>`;
};
export function loanCard(loan) {
  return `<div class="card-top"><strong>${stateLabel(loan.status,statusLabel(loan.status,loan.status_display))}</strong><span>№ ${escape(loan.id)}</span></div><h3>${escape(loan.item_name)}</h3><p>${loan.serial_num ? `${tr('Инв. №')} ${escape(loan.serial_num)}` : `${tr('Количество')}: ${escape(loan.quantity)}`}</p><p>${dateMarkup(loan.start_time)} -> ${dateMarkup(loan.due_time)}</p>${loan.user ? `<p>${escape(loan.user.email)} · ${escape(loan.user.group_name)}</p>` : ''}<p>${tr('Выдано')}: ${dateMarkup(loan.actual_issued_at)}<br>${tr('Возвращено')}: ${dateMarkup(loan.returned_at)}</p>`;
}

export function statusLabel(value, fallback = value) {
  const labels = Object.fromEntries([...loanStatuses, ...requestStatuses]);
  labels.failed = 'Не выполнено';
  return labels[value] ? tr(labels[value]) : escape(fallback);
}
export const conditionLabel = item => {
  const label = Object.fromEntries(conditions)[item.condition];
  return stateLabel(item.condition, label ? tr(label) : escape(item.condition_display || item.condition));
};
export const isBookable = item => {
  const tech = item.technical_status || (['repair', 'blacklist', 'maintenance', 'written_off'].includes(item.status) ? item.status : 'available');
  if (['repair', 'blacklist', 'maintenance', 'written_off'].includes(tech)) return false;
  if (item.condition && item.condition !== 'ok') return false;
  return true;
};
export const occupancy = item => {
  if (!isBookable(item)) {
    const state = item.technical_status && item.technical_status !== 'available' ? item.technical_status : 'blacklist';
    return stateLabel(state, tr('Недоступно'));
  }
  const value = item.occupancy || item.status;
  const label = {available:'Свободно',reserved:'Забронировано сейчас',issued:'Выдано на руки',overdue:'Возврат просрочен'}[value];
  return stateLabel(value, label ? tr(label) : escape(item.occupancy_display || item.status_display || item.status));
};
export const technical = item => {
  const label = {available:'В эксплуатации',repair:'На ремонте',blacklist:'Списано',maintenance:'На обслуживании',written_off:'Списано'}[item.technical_status];
  return label ? stateLabel(item.technical_status, tr(label)) : conditionLabel(item);
};
