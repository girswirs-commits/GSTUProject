import {api} from './api.js';
import {$, escape, dialog, options, action, message, showError, date, requestStatuses} from './ui.js';
export async function requestDialog(user, equipment, onDone = async () => {}) {
  const modal = dialog(equipment ? 'Заявка на ремонт' : 'Новая заявка', `<form id="request-form"><label>Тип заявки<select name="request_type">${options([['new','Закупка'],['repair','Ремонт']])}</select></label><label id="request-name">Название предмета<input name="requested_item_name" maxlength="255" required></label><label id="request-equipment" hidden>Прибор<select name="equipment_id"></select></label><label>Описание<textarea name="description" rows="4" required></textarea></label><button>Отправить заявку</button><p class="form-message" role="status"></p></form>`);
  const form = $('#request-form', modal), notice = $('.form-message', form);
  const select = form.elements.equipment_id;
  form.onsubmit = event => event.preventDefault();
  $('button', form).disabled = true;
  if (user?.is_blocked) message(notice, 'Ваш аккаунт заблокирован. Допустимость заявки проверит сервер.');
  const toggle = () => { const repair = form.elements.request_type.value === 'repair'; $('#request-name', form).hidden = repair; $('#request-equipment', form).hidden = !repair; form.elements.requested_item_name.required = !repair; select.required = repair; };
  form.elements.request_type.onchange = toggle;
  if (equipment) {
    select.innerHTML = `<option value="${escape(equipment.id)}">${escape(equipment.name)} (${escape(equipment.serial_num)})</option>`;
    form.elements.request_type.value = 'repair'; form.elements.request_type.disabled = true; toggle();
  } else {
    try { const items = await api('/api/equipment/'); select.innerHTML = '<option value="">Выберите прибор</option>' + items.map(item => `<option value="${escape(item.id)}">${escape(item.name)} (${escape(item.serial_num)})</option>`).join(''); }
    catch (error) { showError(notice, error); }
  }
  $('button', form).disabled = false;
  form.onsubmit = event => { event.preventDefault(); action($('button', form), notice, async () => {
    const type = form.elements.request_type.value;
    const body = {request_type:type, description:form.elements.description.value};
    if (type === 'repair') body.equipment_id = Number(select.value); else body.requested_item_name = form.elements.requested_item_name.value;
    const result = await api('/api/requests/', {method:'POST', body});
    form.replaceChildren(); const success = document.createElement('p'); message(success, result.detail || 'Заявка зарегистрирована.'); form.append(success); await onDone();
  }); };
}
export function renderRequests(root, items, admin = false, onChange = async () => {}) {
  root.className = 'live-list'; root.replaceChildren();
  if (!items.length) { root.textContent = 'Заявок пока нет.'; return; }
  for (const item of items) {
    const card = document.createElement('article'); card.className = 'card';
    card.innerHTML = `<h3>№ ${escape(item.id)} · ${escape(item.title)}</h3><p>${escape(item.request_type_display || item.request_type)} · ${escape(item.status_display || item.status)}</p><p>${escape(item.description)}</p><p>${escape(item.equipment_serial)} ${admin ? escape(item.user_email) : ''}</p><p>${escape(date(item.created_at))}</p><p>Ответ: ${escape(item.admin_comment || 'Пока нет')}</p>`;
    if (admin) {
      const form = document.createElement('form'); form.className = 'actions';
      form.innerHTML = `<label>Новый статус<select name="status">${options(requestStatuses.slice(2))}</select></label><label>Комментарий<textarea name="admin_comment" rows="2"></textarea></label><button>Сохранить</button><p class="form-message" role="status"></p>`;
      if (item.status !== 'pending') form.elements.status.value = item.status;
      form.elements.admin_comment.value = item.admin_comment || '';
      $('button', form).disabled = false;
  form.onsubmit = event => { event.preventDefault(); action($('button', form), $('.form-message', form), async () => {
        await api(`/api/requests/${item.id}/resolve/`, {method:'POST', body:Object.fromEntries(new FormData(form))});
        message($('.form-message', form), 'Статус сохранён.'); await onChange();
      }); };
      card.append(form);
    }
    root.append(card);
  }
}
