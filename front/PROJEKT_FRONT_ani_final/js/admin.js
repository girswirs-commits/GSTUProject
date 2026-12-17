import {tr, t, setText} from './i18n.js';
import {api, query} from './api.js';
import {$, escape, session, isAdmin, profile, message, showError, loanCard, action, options, loanStatuses, requestStatuses, requestTypes, equipmentStatuses, adminEquipmentStatuses, conditions, dateMarkup, stateLabel, conditionLabel, occupancy, technical, dialog, readForm, renderMultiFilter} from './ui.js';
import {renderRequests} from './requests.js';
const user = await session(true);
if (!user) location.replace('/index.html');
let panel = 'loans', generation = 0, categoriesCache = null;
const filter = $('#admin-filter'), root = $('#admin-results'), notice = $('#admin-message');
const eventActionOptions = [
  ['created', 'Создание брони'],
  ['issue', 'Выдача на руки'],
  ['return', 'Приёмка возврата'],
  ['cancel', 'Отмена брони'],
  ['auto_cancel', 'Автоотмена'],
  ['overdue', 'Просрочено'],
  ['block', 'Блокировка'],
  ['unblock', 'Разблокировка'],
  ['request_created', 'Создание заявки'],
  ['request_status', 'Смена статуса заявки'],
  ['equipment_created', 'Добавление прибора'],
  ['equipment_updated', 'Изменение прибора'],
  ['equipment_deleted', 'Удаление прибора'],
];
const statusOptions = () => {
  const statusWrap = $('#admin-status-wrap'), statusBox = $('#admin-status-filter'), statusLabelEl = $('#admin-status-label');
  const typeWrap = $('#admin-type-wrap'), typeBox = $('#admin-type-filter'), userWrap = $('#admin-user-status-wrap');
  statusWrap.hidden = ['users', 'statistics', 'sync-jobs'].includes(panel);
  typeWrap.hidden = panel !== 'requests';
  userWrap.hidden = panel !== 'users';
  filter.elements.search.parentElement.hidden = ['requests', 'statistics', 'sync-jobs'].includes(panel);
  const searchPlaceholder = panel === 'equipment' ? 'Название, инв. №' : panel === 'users' ? 'Email или группа' : 'Email, группа, предмет';
  filter.elements.search.dataset.i18nPlaceholder = searchPlaceholder;
  filter.elements.search.placeholder = t(searchPlaceholder);
  filter.hidden = ['statistics', 'sync-jobs'].includes(panel);
  if (panel === 'loans') {
    setText(statusLabelEl, 'Статус');
    renderMultiFilter(statusBox, {name: 'status', emptyLabel: 'Все статусы', items: loanStatuses.slice(1)});
  } else if (panel === 'requests') {
    setText(statusLabelEl, 'Статус');
    renderMultiFilter(statusBox, {name: 'status', emptyLabel: 'Все статусы', items: requestStatuses.slice(1)});
    renderMultiFilter(typeBox, {name: 'request_type', emptyLabel: 'Все типы', items: requestTypes});
  } else if (panel === 'equipment') {
    setText(statusLabelEl, 'Статус');
    renderMultiFilter(statusBox, {name: 'status', emptyLabel: 'Все статусы', items: equipmentStatuses});
  } else if (panel === 'events') {
    setText(statusLabelEl, 'Действие');
    renderMultiFilter(statusBox, {name: 'action', emptyLabel: 'Все события', items: eventActionOptions});
  } else {
    statusBox.replaceChildren();
  }
  if (panel !== 'requests') typeBox.replaceChildren();
};
async function loadCategories() {
  if (!categoriesCache) categoriesCache = await api('/api/categories/');
  return categoriesCache;
}
async function load() {
  const current = ++generation, currentPanel = panel;
  root.className = 'live-list'; root.replaceChildren(); message(notice, 'Загрузка…');
  const values = readForm(filter);
  if (panel !== 'users') delete values.is_blocked;
  if (panel !== 'requests') delete values.request_type;
  if (panel === 'requests') delete values.search;
  if (panel !== 'events') delete values.action;
  if (['events', 'users', 'statistics', 'sync-jobs'].includes(panel)) delete values.status;
  const path = panel === 'requests' ? '/api/requests/' : panel === 'equipment' ? '/api/equipment/' : `/api/manage/${panel === 'statistics' ? 'stats' : panel === 'sync-jobs' ? 'users/sync-jobs' : panel}/`;
  try {
    const data = await api(`${path}?${query(values)}`);
    if (current !== generation) return;
    message(notice);
    if (currentPanel === 'sync-jobs') renderSync(data);
    else if (currentPanel === 'requests') renderRequests(root, data, true, load);
    else if (currentPanel === 'equipment') renderEquipment(data);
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
async function openEquipmentForm(item = null) {
  const modal = dialog(item ? 'Редактировать оборудование' : 'Добавить оборудование', '<p id="eq-form-loading" role="status"><span data-i18n="Загрузка…">Загрузка…</span></p><div id="eq-form-host"></div>');
  const loading = $('#eq-form-loading', modal), host = $('#eq-form-host', modal);
  try {
    const categories = await loadCategories();
    if (!modal.open || !host.isConnected) return;
    message(loading);
    const catOpts = categories.map(c => `<option value="${escape(c.id)}">${escape(c.name)}</option>`).join('');
    host.innerHTML = `<form id="equipment-crud-form">
      <label><span data-i18n="Наименование">Наименование</span><input name="name" maxlength="255" required></label>
      <label><span data-i18n="Инв. №">Инв. №</span><input name="serial_num" maxlength="255" required></label>
      <label><span data-i18n="Категория">Категория</span><select name="category_id" required><option value="" data-i18n="Выберите категорию">Выберите категорию</option>${catOpts}</select></label>
      <label><span data-i18n="Технический статус">Технический статус</span><select name="status">${options(adminEquipmentStatuses)}</select></label>
      <label><span data-i18n="Состояние">Состояние</span><select name="condition">${options(conditions)}</select></label>
      <button type="submit"><span data-i18n="${item ? 'Сохранить' : 'Добавить'}">${item ? 'Сохранить' : 'Добавить'}</span></button>
      <p class="form-message" role="status"></p>
    </form>`;
    const form = $('#equipment-crud-form', host), feedback = $('.form-message', form);
    const allowedConditionsByStatus = {
      available: ['ok'],
      repair: ['broken', 'damaged_case'],
      blacklist: ['broken', 'lost', 'damaged_case'],
    };
    const syncConditions = (preferred = null) => {
      const allowed = allowedConditionsByStatus[form.elements.status.value] || ['ok'];
      const current = preferred || form.elements.condition.value;
      const filtered = conditions.filter(([val]) => allowed.includes(val));
      form.elements.condition.innerHTML = options(filtered);
      form.elements.condition.value = allowed.includes(current) ? current : allowed[0];
    };
    if (item) {
      form.elements.name.value = item.name || '';
      form.elements.serial_num.value = item.serial_num || '';
      form.elements.category_id.value = String(item.category_id || '');
      form.elements.status.value = item.technical_status || (['available', 'repair', 'blacklist'].includes(item.status) ? item.status : 'available');
      syncConditions(item.condition || 'ok');
    } else {
      syncConditions('ok');
    }
    form.elements.status.onchange = () => syncConditions();
    form.onsubmit = event => {
      event.preventDefault();
      action($('button[type="submit"]', form), feedback, async () => {
        const name = form.elements.name.value.trim();
        const serial_num = form.elements.serial_num.value.trim();
        const category_id = Number(form.elements.category_id.value);
        if (!name || name.length > 255) throw new Error('Введите наименование длиной до 255 символов.');
        if (!serial_num || serial_num.length > 255) throw new Error('Введите инвентарный номер длиной до 255 символов.');
        if (!Number.isInteger(category_id) || category_id < 1) throw new Error('Выберите категорию.');
        const body = {
          name,
          serial_num,
          category_id,
          status: form.elements.status.value,
          condition: form.elements.condition.value,
        };
        if (item) await api(`/api/manage/equipment/${item.id}/`, {method: 'PATCH', body});
        else await api('/api/manage/equipment/', {method: 'POST', body});
        modal.close();
        await load();
      });
    };
  } catch (error) { showError(loading, error); }
}
function renderEquipment(items) {
  const toolbar = document.createElement('div'); toolbar.className = 'actions';
  const addBtn = document.createElement('button'); addBtn.type = 'button'; addBtn.className = 'btn-primary'; setText(addBtn, 'Добавить оборудование');
  addBtn.onclick = () => openEquipmentForm(null);
  toolbar.append(addBtn); root.append(toolbar);
  if (!items.length) { message(notice, 'Записей по выбранным условиям нет.'); return; }
  for (const item of items) {
    const card = document.createElement('article'); card.className = 'card';
    card.innerHTML = `<div class="card-top"><strong>${technical(item)} · ${occupancy(item)}</strong><span>№ ${escape(item.id)}</span></div><h3>${escape(item.name)}</h3><p>${escape(item.category_name)} · ${tr('Инв. №')} ${escape(item.serial_num)}</p><p>${tr('Состояние')}: ${conditionLabel(item)}</p>`;
    const actions = document.createElement('div'); actions.className = 'actions';
    const feedback = document.createElement('p'); feedback.setAttribute('role', 'status');
    const editBtn = document.createElement('button'); editBtn.type = 'button'; setText(editBtn, 'Редактировать');
    editBtn.onclick = () => openEquipmentForm(item);
    const delBtn = document.createElement('button'); delBtn.type = 'button'; delBtn.className = 'btn-danger'; setText(delBtn, 'Удалить');
    delBtn.onclick = () => {
      if (!confirm(t('Удалить прибор «{name}» ({serial})?', {name: item.name, serial: item.serial_num}))) return;
      action(delBtn, feedback, async () => {
        await api(`/api/manage/equipment/${item.id}/`, {method: 'DELETE'});
        await load();
      });
    };
    actions.append(editBtn, delBtn);
    card.append(actions, feedback);
    root.append(card);
  }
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
    equipment_created: 'Добавление прибора',
    equipment_updated: 'Изменение прибора',
    equipment_deleted: 'Удаление прибора',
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
    available: 'В эксплуатации',
    repair: 'На ремонте',
    blacklist: 'Списано',
    deleted: 'Удалено',
  };
  return stateLabel(status, map[status] ? tr(map[status]) : escape(status));
};

const eventTarget = event => {
  if (event.loan_id) return tr('Бронь № {id}', {id: event.loan_id});
  if (event.request_id) return tr('Заявка № {id}', {id: event.request_id});
  if (event.action?.startsWith('equipment_') && event.details?.equipment_id) {
    return tr('Прибор № {id}', {id: event.details.equipment_id});
  }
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

const conditionText = value => {
  const label = Object.fromEntries(conditions)[value];
  return label ? stateLabel(value, tr(label)) : escape(String(value ?? '—'));
};

const formatEquipmentChanges = changes => {
  if (!changes || typeof changes !== 'object') return [];
  const fieldLabels = {
    name: 'Наименование',
    serial_num: 'Инв. №',
    category_id: 'Категория',
    status: 'Статус',
    condition: 'Состояние',
  };
  const lines = [];
  for (const [field, pair] of Object.entries(changes)) {
    if (!Array.isArray(pair) || pair.length !== 2) continue;
    const [oldVal, newVal] = pair;
    const label = fieldLabels[field] ? tr(fieldLabels[field]) : escape(field);
    const fmt = v => field === 'status' ? eventStatus(v) : field === 'condition' ? conditionText(v) : field === 'category_id' ? `#${escape(v)}` : escape(String(v ?? '—'));
    lines.push(`${label}: ${fmt(oldVal)} → ${fmt(newVal)}`);
  }
  return lines;
};

const eventDetails = (details, actionName = '') => {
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
  if (details.changes && typeof details.changes === 'object') {
    parts.push(...formatEquipmentChanges(details.changes));
  }
  const hiddenKeys = new Set(['reason', 'comment', 'changes']);
  if (actionName.startsWith('equipment_')) {
    hiddenKeys.add('name');
    hiddenKeys.add('serial_num');
    hiddenKeys.add('equipment_id');
  }
  for (const [key, value] of Object.entries(details)) {
    if (!hiddenKeys.has(key) && value !== null && value !== undefined && value !== '') {
      parts.push(`${escape(key)}: ${escape(typeof value === 'object' ? JSON.stringify(value) : String(value))}`);
    }
  }
  return parts.length ? parts.join('<br>') : '—';
};

function renderEvents(events) {
  if (!events.length) { message(notice, 'Событий пока нет.'); return; }
  const eventItem = event => {
    if (!event.item_name && !event.serial_num) return '—';
    return event.serial_num ? `${escape(event.item_name || '')} (${escape(event.serial_num)})` : escape(event.item_name);
  };
  root.innerHTML = `<div class="table-wrap"><table><thead><tr><th><span data-i18n="Время">Время</span></th><th><span data-i18n="Действие">Действие</span></th><th><span data-i18n="Исполнитель">Исполнитель</span></th><th><span data-i18n="Группа">Группа</span></th><th><span data-i18n="Предмет">Предмет</span></th><th><span data-i18n="Объект">Объект</span></th><th><span data-i18n="Изменение">Изменение</span></th><th><span data-i18n="Детали">Детали</span></th></tr></thead><tbody>${events.map(event => `<tr><td>${dateMarkup(event.created_at)}</td><td>${eventAction(event.action)}</td><td>${event.actor?.email || event.actor?.id ? escape(event.actor.email || event.actor.id) : tr('Система')}</td><td>${event.group_name ? escape(event.group_name) : '—'}</td><td>${eventItem(event)}</td><td>${eventTarget(event)}</td><td>${eventChange(event)}</td><td>${eventDetails(event.details, event.action)}</td></tr>`).join('')}</tbody></table></div>`;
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
