import {api, query} from './api.js';
import {$, escape, session, isAdmin, profile, message, showError, loanCard, action, options, loanStatuses, requestStatuses, conditions, date} from './ui.js';
import {renderRequests} from './requests.js';
const user = await session(true);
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
    form.innerHTML = `<label>Состояние при ${issue ? 'выдаче' : 'возврате'}<select name="condition">${options(conditions)}</select></label><button>${issue ? 'Выдать' : 'Принять возврат'}</button>`;
    form.onsubmit = event => { event.preventDefault(); action($('button', form), feedback, async () => {
      await api(`/api/manage/loans/${item.id}/${issue ? 'issue' : 'return'}/`, {method:'POST', body:{[issue ? 'condition_on_issue' : 'condition_on_return']:form.elements.condition.value}}); await load();
    }); };
    card.append(form);
    if (issue) {
      const cancel = document.createElement('button'); cancel.textContent = 'Отменить бронь';
      cancel.onclick = () => action(cancel, feedback, async () => { await api(`/api/bookings/${item.id}/cancel/`, {method:'POST'}); await load(); }); card.append(cancel);
    }
  }
  card.append(feedback); root.append(card);
}
function renderUser(item) {
  const card = document.createElement('article'); card.className = 'card';
  card.innerHTML = `<h3>${escape(item.email)}</h3><p>${escape(item.group_name || 'Без группы')} · ${escape(item.role)}</p><p>${item.is_blocked ? 'Заблокирован' : 'Активен'} ${escape(item.blocked_reason || '')}</p>`;
  const form = document.createElement('form'); form.className = 'actions';
  form.innerHTML = `${item.is_blocked ? '' : '<label>Причина блокировки<input name="blocked_reason" required></label>'}<button>${item.is_blocked ? 'Разблокировать' : 'Заблокировать'}</button><p class="form-message" role="status"></p>`;
  form.onsubmit = event => { event.preventDefault(); action($('button', form), $('.form-message', form), async () => {
    await api(`/api/manage/users/${encodeURIComponent(item.id)}/block/`, {method:'POST', body:{is_blocked:!item.is_blocked, blocked_reason:form.elements.blocked_reason?.value || ''}}); await load();
  }); };
  card.append(form); root.append(card);
}
function renderEvents(events) {
  if (!events.length) { message(notice, 'Событий пока нет.'); return; }
  root.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Время</th><th>Действие</th><th>Исполнитель</th><th>Объект</th><th>Изменение</th><th>Детали</th></tr></thead><tbody>${events.map(event => `<tr><td>${escape(date(event.created_at))}</td><td>${escape(event.action)}</td><td>${escape(event.actor?.email || event.actor?.id || 'Система')}</td><td>${escape(event.loan_id ? `Бронь № ${event.loan_id}` : event.target_user_id || '')}</td><td>${escape(event.previous_status || '')} -> ${escape(event.new_status || '')}</td><td>${escape(typeof event.details === 'object' ? JSON.stringify(event.details) : event.details)}</td></tr>`).join('')}</tbody></table></div>`;
}
function renderSync(jobs) {
  const form = document.createElement('form'); form.className = 'widget-card';
  form.innerHTML = `<h3>Импорт пользователей из CSV</h3><p>Колонки: email, first_name, last_name, role; group_name необязательна. Роль user. Пароли не включайте в файл. UTF-8, до 5 МиБ и 1000 строк.</p><label>CSV-файл<input type="file" name="csv_file" accept=".csv,text/csv" required></label><button>Импортировать</button><p class="form-message" role="status"></p>`;
  form.onsubmit = event => { event.preventDefault(); action($('button', form), $('.form-message', form), async () => {
    const file = form.elements.csv_file.files[0];
    if (!file || file.size > 5 * 1024 * 1024) throw new Error('Выберите CSV размером до 5 МиБ.');
    const result = await api('/api/manage/users/import/', {method:'POST', body:new FormData(form)});
    message($('.form-message', form), result.detail || 'Файл обработан.');
    const report = document.createElement('div'); report.innerHTML = `<p>Создано: ${escape(result.created_django ?? 0)}. Обновлено: ${escape(result.updated_django ?? 0)}. В очереди: ${escape(result.queued ?? 0)}.</p><ul>${(result.details || []).map(row => `<li>${escape(row.email)} · ${escape(row.django_status)} · ${escape(row.keycloak_status)}</li>`).join('')}</ul>`; form.append(report);
    form.reset();
    await refreshJobs();
  }); };
  const refresh = document.createElement('button'); refresh.textContent = 'Обновить статусы синхронизации';
  const list = document.createElement('div');
  async function refreshJobs() {
    draw(await api('/api/manage/users/sync-jobs/'));
  }
  function draw(items) {
    list.innerHTML = `<h3>Синхронизация с Keycloak</h3><div class="table-wrap"><table><thead><tr><th>Пользователь</th><th>Состояние</th><th>Попытки</th><th>Следующая попытка</th><th>Ошибка</th><th>Обновлено</th></tr></thead><tbody>${items.map(job => `<tr><td>${escape(job.user?.email || job.user?.id || job.user)}</td><td>${escape(job.state)}</td><td>${escape(job.attempts)}</td><td>${escape(date(job.next_retry))}</td><td>${escape(job.last_error)}</td><td>${escape(date(job.updated_at))}</td></tr>`).join('')}</tbody></table>${items.length ? '' : '<p>Заданий синхронизации пока нет.</p>'}</div>`;
  }
  refresh.onclick = () => action(refresh, notice, async () => { await refreshJobs(); message(notice); });
  root.append(form, refresh, list); draw(jobs);
}
function renderStats(data) {
  const labels = {total_bookings:'Всего броней',active_bookings:'Активные брони',overdue_bookings:'Просроченные брони',total_equipment:'Приборы'};
  root.innerHTML = `<div class="cards-grid">${Object.entries(labels).map(([key,label]) => `<article class="card"><h3>${label}</h3><strong>${escape(data.counters?.[key] ?? 'Нет данных')}</strong></article>`).join('')}</div><div class="widget-card"><h3>Топ оборудования за текущий месяц</h3><ol>${(data.top_equipment || []).map(item => `<li>${escape(item.name)} · ${escape(item.count)} броней</li>`).join('') || '<li>Бронирований пока нет</li>'}</ol></div><div class="widget-card"><h3>Бронирования по группам</h3><ul>${(data.groups || []).map(item => `<li>${escape(item.group_name || 'Без группы')} · ${escape(item.total_bookings)}</li>`).join('') || '<li>Данных пока нет</li>'}</ul></div>`;
}
if (isAdmin(user)) {
  $('#admin-content').hidden = false; profile(user); statusOptions();
  filter.onsubmit = event => { event.preventDefault(); load(); };
  document.querySelectorAll('[data-panel]').forEach(button => button.onclick = () => {
    panel = button.dataset.panel; document.querySelectorAll('[data-panel]').forEach(tab => tab.classList.toggle('active', tab === button)); statusOptions(); load();
  });
  await load();
} else if (user) message($('#session-message'), 'Этот раздел доступен только администратору кафедры.', true);
