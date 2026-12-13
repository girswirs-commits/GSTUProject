import {tr, t, setText} from './i18n.js';
import {api, query} from './api.js';
import {$, escape, session, isAdmin, profile, message, showError, loanCard, action, options, loanStatuses, requestStatuses, conditions, dateMarkup, stateLabel} from './ui.js';
import {renderRequests} from './requests.js';
const user = await session(true);
if (!user) location.replace('/index.html');
let panel = 'loans', generation = 0;
const filter = $('#admin-filter'), root = $('#admin-results'), notice = $('#admin-message');
const statusOptions = () => {
  filter.elements.status.innerHTML = options(panel === 'loans' ? loanStatuses : panel === 'requests' ? requestStatuses : panel === 'users' ? [['','Все пользователи'],['true','Заблокированные'],['false','Активные']] : [['','Все события']]);
  filter.elements.status.parentElement.hidden = ['events','statistics','sync-jobs'].includes(panel);
  filter.elements.search.parentElement.hidden = ['requests','statistics','sync-jobs'].includes(panel);
  filter.hidden = ['statistics','sync-jobs'].includes(panel);
};
async function load() {
  const current = ++generation, currentPanel = panel;
  root.className = 'live-list'; root.replaceChildren(); message(notice, 'Загрузка…');
  const values = Object.fromEntries(new FormData(filter));
  if (panel === 'users') { values.is_blocked = values.status; delete values.status; }
  if (panel === 'events') delete values.status;
  if (panel === 'requests') delete values.search;
  const path = panel === 'requests' ? '/api/requests/' : `/api/manage/${panel === 'statistics' ? 'stats' : panel === 'sync-jobs' ? 'users/sync-jobs' : panel}/`;
  try {
    const data = await api(`${path}?${query(values)}`);
    if (current !== generation) return;
    message(notice);
    if (currentPanel === 'sync-jobs') renderSync(data);
    else if (currentPanel === 'requests') renderRequests(root, data, true, load);
    else if (currentPanel === 'statistics') renderStats(data);
    else if (currentPanel === 'events') renderEvents(data);
    else if (!data.length) message(notice, 'Записей по выбранным условиям нет.');
    else for (const item of data) {
      if (currentPanel === 'loans') renderLoan(item); else renderUser(item);
    }
  } catch (error) { if (current === generation) showError(notice, error); }
}
function renderLoan(item) {
  const card = document.createElement('article'); card.className = 'card'; card.innerHTML = loanCard(item);
  const feedback = document.createElement('p'); feedback.setAttribute('role','status');
  if (['reserved','issued','overdue'].includes(item.status)) {
    const form = document.createElement('form'); form.className = 'actions';
    const issue = item.status === 'reserved';
    form.innerHTML = `<label>${tr(issue ? 'Состояние при выдаче' : 'Состояние при возврате')}<select name="condition">${options(conditions)}</select></label><button>${tr(issue ? 'Выдать' : 'Принять возврат')}</button>`;
    form.onsubmit = event => { event.preventDefault(); action($('button', form), feedback, async () => {
      await api(`/api/manage/loans/${item.id}/${issue ? 'issue' : 'return'}/`, {method:'POST', body:{[issue ? 'condition_on_issue' : 'condition_on_return']:form.elements.condition.value}}); await load();
    }); };
    card.append(form);
    if (issue) {
      const cancel = document.createElement('button'); setText(cancel, 'Отменить бронь');
      cancel.className = 'btn-danger';
      cancel.onclick = () => action(cancel, feedback, async () => { await api(`/api/bookings/${item.id}/cancel/`, {method:'POST'}); await load(); }); card.append(cancel);
    }
  }
  card.append(feedback); root.append(card);
}
function renderUser(item) {
  const card = document.createElement('article'); card.className = 'card';
  card.innerHTML = `<h3>${escape(item.email)}</h3><p>${item.group_name ? escape(item.group_name) : tr('Без группы')} · ${tr(item.role==='admin'?'Администратор':'Пользователь')}</p><p>${stateLabel(item.is_blocked ? 'blocked' : 'active',tr(item.is_blocked ? 'Заблокирован' : 'Активен'))} ${escape(item.blocked_reason || '')}</p>`;
  const form = document.createElement('form'); form.className = 'actions';
  const isSelf = user && (String(item.id) === String(user.id) || (item.email && user.email && item.email.toLowerCase() === user.email.toLowerCase()));
  if (isSelf && !item.is_blocked) {
    form.innerHTML = `<button type="button" disabled title="${escape(t('Нельзя заблокировать собственную учётную запись'))}">${tr('Заблокировать')}</button><p class="form-message" role="status">${tr('Нельзя заблокировать собственную учётную запись')}</p>`;
  } else {
    form.innerHTML = `${item.is_blocked ? '' : '<label><span data-i18n="Причина блокировки">Причина блокировки</span><input name="blocked_reason" required></label>'}<button class="${item.is_blocked ? 'btn-primary' : 'btn-danger'}">${tr(item.is_blocked ? 'Разблокировать' : 'Заблокировать')}</button><p class="form-message" role="status"></p>`;
    form.onsubmit = event => { event.preventDefault(); action($('button', form), $('.form-message', form), async () => {
      await api(`/api/manage/users/${encodeURIComponent(item.id)}/block/`, {method:'POST', body:{is_blocked:!item.is_blocked, blocked_reason:form.elements.blocked_reason?.value || ''}}); await load();
    }); };
  }
  card.append(form); root.append(card);
}
const eventAction = action => {
  const map = {
    created: 'Создание брони',
    issue: 'Выдача на руки',
    return: 'Приёмка возврата',
    cancel: 'Отмена брони',
    auto_cancel: 'Автоотмена',
    overdue: 'Просрочено',
    block: 'Блокировка',
    unblock: 'Разблокировка',
    request_created: 'Создание заявки',
    request_status: 'Смена статуса заявки',
  };
  return map[action] ? tr(map[action]) : escape(action);
};

const eventStatus = status => {
  if (!status) return '—';
  const map = {
    active: 'Активен',
    blocked: 'Заблокирован',
    reserved: 'Ожидает выдачи',
    issued: 'На руках',
    overdue: 'Просрочено',
    returned: 'Возвращено',
    cancelled: 'Отменено',
    pending: 'На рассмотрении',
    approved: 'Одобрено',
    in_progress: 'В работе',
    completed: 'Завершено',
    rejected: 'Отклонено',
    failed: 'Не выполнено',
  };
  return stateLabel(status, map[status] ? tr(map[status]) : escape(status));
};

const eventTarget = event => {
  if (event.loan_id) return tr('Бронь № {id}', {id: event.loan_id});
  if (event.request_id) return tr('Заявка № {id}', {id: event.request_id});
  if (event.target_user?.email) {
    const fullName = [event.target_user.first_name, event.target_user.last_name].filter(Boolean).join(' ');
    const display = fullName ? `${fullName} (${event.target_user.email})` : event.target_user.email;
    return `${tr('Пользователь')}: ${escape(display)}`;
  }
  if (event.target_user_id) {
    return `${tr('Пользователь')} (${escape(event.target_user_id.slice(0, 8))}…)`;
  }
  return '—';
};

const eventChange = event => {
  if (!event.previous_status && !event.new_status) return '—';
  const prev = event.previous_status ? eventStatus(event.previous_status) : '—';
  const next = event.new_status ? eventStatus(event.new_status) : '—';
  return `${prev} → ${next}`;
};

const eventDetails = details => {
  if (!details || typeof details !== 'object') {
    return details ? escape(String(details)) : '—';
  }
  const parts = [];
  if (details.reason) {
    parts.push(`${tr('Причина')}: ${escape(details.reason)}`);
  }
  if (details.comment) {
    parts.push(`${tr('Комментарий')}: ${escape(details.comment)}`);
  }
  for (const [key, value] of Object.entries(details)) {
    if (key !== 'reason' && key !== 'comment' && value !== null && value !== undefined && value !== '') {
      parts.push(`${escape(key)}: ${escape(typeof value === 'object' ? JSON.stringify(value) : String(value))}`);
    }
  }
  return parts.length ? parts.join('<br>') : '—';
};

function renderEvents(events) {
  if (!events.length) { message(notice, 'Событий пока нет.'); return; }
  root.innerHTML = `<div class="table-wrap"><table><thead><tr><th><span data-i18n="Время">Время</span></th><th><span data-i18n="Действие">Действие</span></th><th><span data-i18n="Исполнитель">Исполнитель</span></th><th><span data-i18n="Объект">Объект</span></th><th><span data-i18n="Изменение">Изменение</span></th><th><span data-i18n="Детали">Детали</span></th></tr></thead><tbody>${events.map(event => `<tr><td>${dateMarkup(event.created_at)}</td><td>${eventAction(event.action)}</td><td>${event.actor?.email || event.actor?.id ? escape(event.actor.email || event.actor.id) : tr('Система')}</td><td>${eventTarget(event)}</td><td>${eventChange(event)}</td><td>${eventDetails(event.details)}</td></tr>`).join('')}</tbody></table></div>`;
}
function renderSync(jobs) {
  const form = document.createElement('form'); form.className = 'widget-card';
  form.innerHTML = `<h3><span data-i18n="Импорт пользователей из CSV">Импорт пользователей из CSV</span></h3><p><span data-i18n="Колонки: email, first_name, last_name, role; group_name необязательна. Роль user. Пароли не включайте в файл. UTF-8, до 5 МиБ и 1000 строк.">Колонки: email, first_name, last_name, role; group_name необязательна. Роль user. Пароли не включайте в файл. UTF-8, до 5 МиБ и 1000 строк.</span></p><label><span data-i18n="CSV-файл">CSV-файл</span><input type="file" name="csv_file" accept=".csv,text/csv" required></label><button><span data-i18n="Импортировать">Импортировать</span></button><p class="form-message" role="status"></p>`;
  form.onsubmit = event => { event.preventDefault(); action($('button', form), $('.form-message', form), async () => {
    const file = form.elements.csv_file.files[0];
    if (!file || file.size > 5 * 1024 * 1024) throw new Error('Выберите CSV размером до 5 МиБ.');
    const result = await api('/api/manage/users/import/', {method:'POST', body:new FormData(form)});
    message($('.form-message', form), result.detail || 'Файл обработан.',false,{},Boolean(result.detail));
    const report = document.createElement('div'); report.innerHTML = `<p>${tr('Создано: {created}. Обновлено: {updated}. В очереди: {queued}.',{created:result.created_django ?? 0,updated:result.updated_django ?? 0,queued:result.queued ?? 0})}</p><ul>${(result.details || []).map(row => `<li>${escape(row.email)} · ${escape(row.django_status)} · ${escape(row.keycloak_status)}</li>`).join('')}</ul>`; form.append(report);
    form.reset();
    await refreshJobs();
  }); };
  const refresh = document.createElement('button'); setText(refresh, 'Обновить статусы синхронизации');
  const list = document.createElement('div');
  async function refreshJobs() {
    draw(await api('/api/manage/users/sync-jobs/'));
  }
  function draw(items) {
    list.innerHTML = `<h3><span data-i18n="Синхронизация с Keycloak">Синхронизация с Keycloak</span></h3><div class="table-wrap"><table><thead><tr><th><span data-i18n="Пользователь">Пользователь</span></th><th><span data-i18n="Состояние">Состояние</span></th><th><span data-i18n="Попытки">Попытки</span></th><th><span data-i18n="Следующая попытка">Следующая попытка</span></th><th><span data-i18n="Ошибка">Ошибка</span></th><th><span data-i18n="Обновлено">Обновлено</span></th></tr></thead><tbody>${items.map(job => `<tr><td>${escape(job.user?.email || job.user?.id || job.user)}</td><td>${escape(job.state)}</td><td>${escape(job.attempts)}</td><td>${dateMarkup(job.next_retry)}</td><td>${escape(job.last_error)}</td><td>${dateMarkup(job.updated_at)}</td></tr>`).join('')}</tbody></table>${items.length ? '' : '<p><span data-i18n="Заданий синхронизации пока нет.">Заданий синхронизации пока нет.</span></p>'}</div>`;
  }
  refresh.onclick = () => action(refresh, notice, async () => { await refreshJobs(); message(notice); });
  root.append(form, refresh, list); draw(jobs);
}
function renderStats(data) {
  const labels = {total_bookings:'Всего броней',active_bookings:'Активные брони',overdue_bookings:'Просроченные брони',total_equipment:'Приборы'};
  const counters = Object.entries(labels).map(([key, label]) => `<article class="metric-card stats-metric-card"><h3 class="metric-title">${tr(label)}</h3><strong class="metric-value">${data.counters?.[key] == null ? tr('Нет данных') : escape(data.counters[key])}</strong></article>`).join('');
  const topEquipment = (data.top_equipment || []).map(item => `<li>${escape(item.name)} · ${escape(item.count)} ${tr('броней')}</li>`).join('') || '<li><span data-i18n="Бронирований пока нет">Бронирований пока нет</span></li>';
  const groups = (data.groups || []).map(item => `<li>${item.group_name ? escape(item.group_name) : tr('Без группы')} · ${escape(item.total_bookings)}</li>`).join('') || '<li><span data-i18n="Данных пока нет">Данных пока нет</span></li>';
  root.innerHTML = `<div class="stats-dashboard">
    <section class="widget-card stats-panel"><h3><span data-i18n="Топ оборудования за текущий месяц">Топ оборудования за текущий месяц</span></h3><ol class="stats-list">${topEquipment}</ol></section>
    <div class="stats-counters">${counters}</div>
    <section class="widget-card stats-panel"><h3><span data-i18n="Бронирования по группам">Бронирования по группам</span></h3><ul class="stats-list">${groups}</ul></section>
  </div>`;
}
if (isAdmin(user)) {
  $('#admin-content').hidden = false; profile(user); statusOptions();
  filter.onsubmit = event => { event.preventDefault(); load(); };
  document.querySelectorAll('[data-panel]').forEach(button => button.onclick = () => {
    panel = button.dataset.panel; document.querySelectorAll('[data-panel]').forEach(tab => tab.classList.toggle('active', tab === button)); statusOptions(); load();
  });
  await load();
} else if (user) message($('#session-message'), 'Этот раздел доступен только администратору кафедры.', true);
