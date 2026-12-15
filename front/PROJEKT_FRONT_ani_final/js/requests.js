import {tr, setText} from './i18n.js';
import {api} from './api.js';
import {$, escape, dialog, options, action, message, showError, dateMarkup, requestStatuses, statusLabel, stateLabel} from './ui.js';
const DRAFT_KEY = 'gstu_request_draft_v1';
function readDraft() {
  try {
    const raw = sessionStorage.getItem(DRAFT_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch { return null; }
}
function saveDraft(draft) {
  try {
    if (!draft || (!draft.description && !draft.requested_item_name && !draft.equipment_id)) {
      sessionStorage.removeItem(DRAFT_KEY);
      return;
    }
    sessionStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
  } catch {}
}
function clearDraft() {
  try { sessionStorage.removeItem(DRAFT_KEY); } catch {}
}
export function restoreRequestDraft(user, onDone = async () => {}) {
  if (!user) return;
  const draft = readDraft();
  if (!draft?.reopenOnReturn) return;
  if (draft.returnPath && draft.returnPath !== location.pathname) return;
  saveDraft({...draft, reopenOnReturn: false});
  const fixedEquipment = draft.fixedEquipment || null;
  requestDialog(user, fixedEquipment, onDone);
}
export async function requestDialog(user, equipment, onDone = async () => {}) {
  const modal = dialog(equipment ? 'Заявка на ремонт' : 'Новая заявка', `<form id="request-form"><label><span data-i18n="Тип заявки">Тип заявки</span><select name="request_type">${options([['new','Закупка'],['repair','Ремонт']])}</select></label><label id="request-name"><span data-i18n="Название предмета">Название предмета</span><input name="requested_item_name" maxlength="255" required></label><label id="request-equipment" hidden><span data-i18n="Прибор">Прибор</span><select name="equipment_id"></select></label><label><span data-i18n="Описание">Описание</span><textarea name="description" rows="4" maxlength="2000" required></textarea></label><button><span data-i18n="Отправить заявку">Отправить заявку</span></button><p class="form-message" role="status"></p></form>`);
  const form = $('#request-form', modal), notice = $('.form-message', form);
  const select = form.elements.equipment_id;
  form.onsubmit = event => event.preventDefault();
  $('button', form).disabled = true;
  if (user?.is_blocked) message(notice, 'Ваш аккаунт заблокирован. Допустимость заявки проверит сервер.');
  const toggle = () => { const repair = form.elements.request_type.value === 'repair'; $('#request-name', form).hidden = repair; $('#request-equipment', form).hidden = !repair; form.elements.requested_item_name.required = !repair; select.required = repair; };
  const persist = (extra = {}) => saveDraft({
    request_type: form.elements.request_type.value,
    requested_item_name: form.elements.requested_item_name.value,
    equipment_id: select.value,
    description: form.elements.description.value,
    fixedEquipment: equipment ? {id: equipment.id, name: equipment.name, serial_num: equipment.serial_num} : null,
    returnPath: location.pathname,
    reopenOnReturn: false,
    ...extra,
  });
  form.elements.request_type.onchange = () => { toggle(); persist(); };
  form.oninput = () => persist();
  form.onchange = () => persist();
  const draft = readDraft();
  const matchesDraft = draft && (equipment
    ? String(draft.equipment_id) === String(equipment.id)
    : !draft.fixedEquipment);
  if (equipment) {
    select.innerHTML = `<option value="${escape(equipment.id)}">${escape(equipment.name)} (${escape(equipment.serial_num)})</option>`;
    form.elements.request_type.value = 'repair'; form.elements.request_type.disabled = true; toggle();
    if (matchesDraft && draft.description) {
      form.elements.description.value = draft.description;
      if (!user?.is_blocked) message(notice, 'Черновик заявки восстановлен.');
    }
  } else {
    try { const items = await api('/api/equipment/'); select.innerHTML = '<option value="" data-i18n="Выберите прибор">Выберите прибор</option>' + items.map(item => `<option value="${escape(item.id)}">${escape(item.name)} (${escape(item.serial_num)})</option>`).join(''); }
    catch (error) { showError(notice, error); }
    if (matchesDraft) {
      if (['new', 'repair'].includes(draft.request_type)) form.elements.request_type.value = draft.request_type;
      toggle();
      if (draft.requested_item_name) form.elements.requested_item_name.value = draft.requested_item_name;
      if (draft.equipment_id) select.value = String(draft.equipment_id);
      if (draft.description) form.elements.description.value = draft.description;
      if (!user?.is_blocked && (draft.description || draft.requested_item_name)) message(notice, 'Черновик заявки восстановлен.');
    }
  }
  $('button', form).disabled = false;
  form.onsubmit = event => { event.preventDefault(); action($('button', form), notice, async () => {
    const type = form.elements.request_type.value;
    const description = form.elements.description.value.trim();
    if (!description || description.length > 2000) throw new Error('Введите описание длиной до 2000 символов.');
    const body = {request_type:type, description};
    if (type === 'repair') {
      const eqId = Number(select.value);
      if (!Number.isInteger(eqId) || eqId < 1) throw new Error('Выберите прибор.');
      body.equipment_id = eqId;
    } else {
      const itemName = form.elements.requested_item_name.value.trim();
      if (!itemName || itemName.length > 255) throw new Error('Введите название предмета длиной до 255 символов.');
      body.requested_item_name = itemName;
    }
    try {
      const result = await api('/api/requests/', {method:'POST', body});
      clearDraft();
      form.replaceChildren(); const success = document.createElement('p'); message(success, result.detail || 'Заявка зарегистрирована.',false,{},Boolean(result.detail)); form.append(success); await onDone();
    } catch (error) {
      if (error.status === 401) {
        persist({reopenOnReturn: true, returnPath: location.pathname});
        showError(notice, error);
        const hint = document.createElement('div');
        setText(hint, 'Черновик сохранён и восстановится после входа.');
        notice.append(hint);
        return;
      }
      throw error;
    }
  }); };
}
export function renderRequests(root, items, admin = false, onChange = async () => {}) {
  root.className = 'live-list'; root.replaceChildren();
  if (!items.length) { setText(root, 'Заявок пока нет.'); return; }
  for (const item of items) {
    const card = document.createElement('article'); card.className = 'card';
    card.innerHTML = `<h3>№ ${escape(item.id)} · ${escape(item.title)}</h3><p>${['new','repair'].includes(item.request_type) ? tr(item.request_type==='new'?'Закупка':'Ремонт') : escape(item.request_type_display || item.request_type)} · ${stateLabel(item.status,statusLabel(item.status,item.status_display))}</p><p>${escape(item.description)}</p><p>${escape(item.equipment_serial)} ${admin ? escape(item.user_email) : ''}</p><p>${dateMarkup(item.created_at)}</p><p>${tr('Ответ')}: ${item.admin_comment ? escape(item.admin_comment) : tr('Пока нет')}</p>`;
    if (admin) {
      const form = document.createElement('form'); form.className = 'actions';
      form.innerHTML = `<label><span data-i18n="Новый статус">Новый статус</span><select name="status">${options(requestStatuses.slice(2))}</select></label><label><span data-i18n="Комментарий">Комментарий</span><textarea name="admin_comment" rows="2" maxlength="2000"></textarea></label><button><span data-i18n="Сохранить">Сохранить</span></button><p class="form-message" role="status"></p>`;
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
