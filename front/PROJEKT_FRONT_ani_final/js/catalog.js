import {api, query} from './api.js';
import {$, escape, session, message, showError, imageMarkup, dialog, action, date, occupancy, technical} from './ui.js';
import {mountMedia} from './media.js';
import {requestDialog} from './requests.js';
let kind = 'equipment', generation = 0;
const user = await session();
const filter = $('#catalog-filter'), grid = $('#cards-container'), notice = $('#catalog-message');
try {
  const categories = await api('/api/categories/');
  filter.elements.category_id.insertAdjacentHTML('beforeend', categories.map(c => `<option value="${escape(c.id)}">${escape(c.name)}</option>`).join(''));
} catch (error) { showError($('#session-message'), error); }
filter.onsubmit = event => { event.preventDefault(); load(); };
document.querySelectorAll('[data-kind]').forEach(button => button.onclick = () => {
  kind = button.dataset.kind;
  document.querySelectorAll('[data-kind]').forEach(tab => { tab.classList.toggle('active', tab === button); tab.setAttribute('aria-pressed', String(tab === button)); });
  $('#status-filter').hidden = kind === 'batches'; load();
});
$('#new-request').onclick = () => requestDialog(user);
export async function load() {
  const current = ++generation, selectedKind = kind;
  const values = Object.fromEntries(new FormData(filter));
  if (kind === 'batches') delete values.status;
  grid.replaceChildren(); message(notice, 'Загрузка каталога…');
  try {
    const items = await api(`/api/${kind}/?${query(values)}`);
    if (current !== generation) return;
    message(notice, items.length ? `Найдено: ${items.length}` : 'По этим условиям ничего не найдено. Измените фильтры.');
    for (const item of items) {
      const card = document.createElement('article'); card.className = 'card';
      const batch = selectedKind === 'batches';
      card.innerHTML = `${imageMarkup(item.main_image_url, item.name)}<div class="card-category">${escape(item.category_name)}</div><h3>${escape(item.name)}</h3>${batch ? `<p>Доступно ${escape(item.available_quantity)} из ${escape(item.total_quantity)}</p>` : `<p>Инв. № ${escape(item.serial_num)}</p><p>Состояние: ${escape(item.condition_display || item.condition)} · ${escape(technical(item))}</p><p>Занятость: ${escape(occupancy(item))}</p>`}<button class="book-btn">Подробнее и бронь</button>`;
      $('button', card).onclick = () => openItem(item, batch);
      grid.append(card);
    }
  } catch (error) { if (current === generation) showError(notice, error); }
}
async function openItem(item, batch) {
  const modal = dialog(item.name, '<p id="item-message" role="status">Загрузка…</p><div id="item-detail"></div>');
  const notice = $('#item-message', modal);
  try {
    const detail = batch ? item : await api(`/api/equipment/${item.id}/`);
    if (!modal.open || !notice.isConnected) return;
    const area = $('#item-detail', modal);
    area.innerHTML = `${batch ? `<p>Доступно ${escape(item.available_quantity)} из ${escape(item.total_quantity)}</p>` : `<p>Инв. № ${escape(detail.serial_num)}</p><p>Состояние: ${escape(detail.condition_display || detail.condition)} · ${escape(technical(detail))}</p><p>Занятость сейчас: ${escape(occupancy(detail))}</p><h3>Занятые периоды</h3><ul>${(detail.reserved_intervals || []).map(i => `<li>${escape(date(i.start_time))} -> ${escape(date(i.due_time))} (${escape(i.status_display || i.status)})</li>`).join('') || '<li>Запланированных броней нет</li>'}</ul><p>Выданный прибор остаётся на руках до регистрации возврата. Доступность выбранного периода проверяется сервером при бронировании.</p>`}
    <form id="booking-form"><div class="period"><label>Начало<input name="start_time" type="date" required></label><label>Возврат<input name="due_time" type="date" required></label>${batch ? `<label>Количество<input name="quantity" type="number" min="1" max="${Number(item.total_quantity)}" value="1" required></label>` : ''}</div><p>Максимальный срок: ${user?.role === 'admin' ? '14' : '3'} календарных дня. Пользователю доступно не более 2 активных броней.</p><button type="submit">Забронировать</button><p class="form-message" role="status"></p></form>${!batch ? '<button id="repair-request">Сообщить о неисправности</button><section id="media-area" class="media-block"></section>' : ''}`;
    message(notice);
    const form = $('#booking-form', area), button = $('button[type=submit]', form);
    const now = new Date(); now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
    form.elements.start_time.min = form.elements.due_time.min = now.toISOString().slice(0,10);
    form.elements.start_time.onchange = () => { form.elements.due_time.min = form.elements.start_time.value; };
    if (user?.is_blocked) { button.disabled = true; message($('.form-message', form), `Бронирование заблокировано: ${user.blocked_reason || 'обратитесь на кафедру'}`, true); }
    if (!batch && ['repair','blacklist','maintenance','written_off'].includes(detail.technical_status || detail.status)) { button.disabled = true; message($('.form-message', form), 'Этот прибор сейчас недоступен для бронирования.', true); }
    form.onsubmit = event => {
      event.preventDefault();
      if (form.elements.due_time.value < form.elements.start_time.value) { message($('.form-message', form), 'Дата возврата не может быть раньше начала.', true); return; }
      action(button, $('.form-message', form), async () => {
        const body = Object.fromEntries(new FormData(form));
        if (batch) { body.inventory_batch_id = item.id; body.quantity = Number(body.quantity); } else { body.equipment_id = item.id; body.quantity = 1; }
        const result = await api('/api/bookings/', {method:'POST', body});
        form.replaceChildren();
        const feedback = document.createElement('p'); message(feedback, result.detail || 'Бронь создана сервером.');
        const link = document.createElement('a'); link.href = '/profile.html'; link.textContent = 'Открыть мои брони'; form.append(feedback, link);
        await load();
      });
    };
    if (!batch) {
      $('#repair-request', area).onclick = () => requestDialog(user, item);
      await mountMedia($('#media-area', area), item.id, user, load);
    }
  } catch (error) { showError(notice, error); }
}
await load();
