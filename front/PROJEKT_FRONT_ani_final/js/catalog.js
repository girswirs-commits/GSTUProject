import {tr, setText, translatePage} from './i18n.js';
import {openBooking} from './booking-modal.js';
import {api, query} from './api.js';
import {$, escape, session, message, showError, imageMarkup, dialog, dateMarkup, occupancy, technical, conditionLabel, isBookable, readForm, renderMultiFilter, equipmentStatuses} from './ui.js';
import {mountMedia} from './media.js';
import {requestDialog, restoreRequestDraft} from './requests.js';
let kind = 'equipment', generation = 0;
const user = await session();
const filter = $('#catalog-filter'), grid = $('#cards-container'), notice = $('#catalog-message');
filter.elements.search.value = new URLSearchParams(location.search).get('search') || '';
$('#header-search').value = filter.elements.search.value;
$('#header-search').form.onsubmit = event => { event.preventDefault(); filter.elements.search.value = $('#header-search').value; load(); };
renderMultiFilter($('#status-multi-filter'), {name: 'status', emptyLabel: 'Любая', items: equipmentStatuses});
try {
  const categories = await api('/api/categories/');
  renderMultiFilter($('#category-filter'), {name: 'category_id', emptyLabel: 'Все категории', items: categories.map(c => [c.id, c.name]), rawLabels: true});
} catch (error) {
  renderMultiFilter($('#category-filter'), {name: 'category_id', emptyLabel: 'Все категории', items: [], rawLabels: true});
  showError($('#session-message'), error);
}
filter.onsubmit = event => { event.preventDefault(); load(); };
document.querySelectorAll('[data-kind]').forEach(button => button.onclick = () => {
  kind = button.dataset.kind; setText($('#catalog-heading'),kind==='equipment'?'Оборудование':'Методические материалы');
  document.querySelectorAll('[data-kind]').forEach(tab => { tab.classList.toggle('active', tab === button); tab.setAttribute('aria-pressed', String(tab === button)); });
  $('#status-filter').hidden = kind === 'batches'; load();
});
$('#new-request').onclick = () => requestDialog(user);
export async function load() {
  const current = ++generation, selectedKind = kind;
  const values = readForm(filter);
  if (kind === 'batches') delete values.status;
  else values.group = '1';
  grid.replaceChildren(); message(notice, 'Загрузка каталога…');
  try {
    const items = await api(`/api/${kind}/?${query(values)}`);
    if (current !== generation) return;
    message(notice, items.length ? 'Найдено: {count}' : 'По этим условиям ничего не найдено. Измените фильтры.',false,{count:items.length});
    for (const item of items) {
      const card = document.createElement('article'); card.className = 'card';
      const batch = selectedKind === 'batches';
      const instancesHint = !batch && item.instances_count > 1 ? `<br>${tr('Экземпляров: {available} из {total}', {available: item.available_instances_count ?? 0, total: item.instances_count})}` : '';
      const cardBookable = batch ? item.available_quantity > 0 : (item.available_instances_count > 0 || isBookable(item));
      card.innerHTML = `${imageMarkup(item.main_image_url, item.name)}<div class="card-category">${escape(item.category_name)}</div><h4>${escape(item.name)}</h4>${batch ? `<p>${tr('Доступно {available} из {total}',{available:item.available_quantity,total:item.total_quantity})}</p>` : `<p class="card-desc">${tr('Инв. №')} ${escape(item.serial_num)}${instancesHint}<br>${tr('Состояние')}: ${conditionLabel(item)}${item.technical_status ? ` · ${technical(item)}` : ''}</p><p class="status">${tr('Занятость')}: ${occupancy(item)}</p>`}<button class="book-btn"><span data-i18n="${cardBookable ? 'Забронировать' : 'Подробнее'}">${cardBookable ? 'Забронировать' : 'Подробнее'}</span></button>`;
      $('button', card).dataset.itemId = item.id;
      $('button', card).onclick = () => openItem(item, batch);
      grid.append(card);
    }
  } catch (error) { if (current === generation) showError(notice, error); }
}
async function openItem(item, batch) {
  const modal = dialog(item.name, '<p id="item-message" role="status"><span data-i18n="Загрузка…">Загрузка…</span></p><div id="item-detail"></div>', false);
  const notice = $('#item-message', modal);
  try {
    const detail = batch ? item : await api(`/api/equipment/${item.id}/`);
    if (!modal.open || !notice.isConnected) return;
    const instances = !batch && Array.isArray(detail.instances) && detail.instances.length ? detail.instances : [];
    let selected = instances.find(i => i.id === detail.id) || detail;
    const area = $('#item-detail', modal);
    const activeItem = () => (batch ? item : {...detail, ...selected});
    const renderSpec = () => {
      const cur = activeItem();
      $('#item-spec', area).innerHTML = batch
        ? `<tr><td>${tr('Доступно {available} из {total}',{available:item.available_quantity,total:item.total_quantity})}</td></tr>`
        : `<tr><th>${tr('Инв. №')}</th><td>${escape(cur.serial_num)}</td></tr><tr><th>${tr('Состояние')}</th><td>${conditionLabel(cur)}${cur.technical_status ? ` · ${technical(cur)}` : ''}</td></tr><tr><th>${tr('Занятость сейчас')}</th><td>${occupancy(cur)}</td></tr>`;
      if (!batch) {
        $('#item-intervals', area).innerHTML = (cur.reserved_intervals || []).map(i=>`<li>${dateMarkup(i.start_time)} -> ${dateMarkup(i.due_time)}</li>`).join('') || `<li>${tr('Запланированных броней нет')}</li>`;
        $('#item-picked', area).innerHTML = `${tr('Инв. №')} ${escape(cur.serial_num)}`;
      }
      const bookBtn = $('#book-button', area);
      const canBook = batch ? item.available_quantity > 0 : isBookable(cur);
      bookBtn.disabled = !canBook;
      setText(bookBtn, canBook ? 'Забронировать' : 'Недоступно для бронирования');
      if (instances.length) {
        const tbody = $('#item-instances-body', area);
        tbody.innerHTML = instances.map(inst => {
          const isCurrent = inst.id === selected.id;
          const canSelect = isBookable(inst);
          const statusHtml = inst.technical_status && inst.technical_status !== 'available' ? technical(inst) : occupancy(inst);
          const actionCell = isCurrent
            ? `<span class="instance-picked">${tr('Выбран ✓')}</span>`
            : canSelect
              ? `<button type="button" class="instance-select-btn" data-select-instance="${escape(inst.id)}">${tr('Выбрать')}</button>`
              : '—';
          return `<tr class="${isCurrent ? 'instance-active' : ''}"><td>${escape(inst.serial_num)}</td><td>${conditionLabel(inst)}</td><td>${statusHtml}</td><td>${actionCell}</td></tr>`;
        }).join('');
        tbody.querySelectorAll('[data-select-instance]').forEach(btn => {
          btn.onclick = () => {
            const next = instances.find(i => String(i.id) === btn.dataset.selectInstance);
            if (next) { selected = next; renderSpec(); translatePage(area); }
          };
        });
      }
    };
    area.innerHTML = `<div class="cols"><section><div class="viewer" id="item-viewer"></div><h2>${tr(batch ? 'Количество' : 'Прибор')}</h2><table class="equipment"><tbody id="item-spec"></tbody></table>${!batch ? `<h2>${tr('Занятые периоды')}</h2><ul class="reserved-intervals" id="item-intervals"></ul>` : ''}</section><section><h2>${tr('Описание')}</h2>${detail.description ? `<p class="desc">${escape(detail.description)}</p>` : ''}<p class="desc">${escape(detail.category?.name || detail.category_name || '')}</p><aside class="warning">${tr('Выданный прибор остаётся на руках до регистрации возврата. Доступность выбранного периода проверяется сервером при бронировании.')}</aside><p class="picked" id="item-picked">${batch ? `${tr('Количество')} ${escape(item.total_quantity)}` : `${tr('Инв. №')} ${escape(selected.serial_num)}`}</p><button class="book" id="book-button">${tr('Забронировать')}</button>${!batch ? `<button class="book-btn" id="repair-request">${tr('Сообщить о неисправности')}</button>` : ''}</section></div>${instances.length ? `<section class="instances-block"><h2>${tr('Экземпляры и брони')}</h2><div class="table-wrap"><table class="instances-table"><thead><tr><th>${tr('Номер')}</th><th>${tr('Состояние')}</th><th>${tr('Статус')}</th><th>${tr('Бронь')}</th></tr></thead><tbody id="item-instances-body"></tbody></table></div></section>` : ''}${!batch ? '<section id="media-area" class="media-block"></section>' : ''}`;
    renderSpec();
    const photos = (detail.images || []).filter(image=>image.image_url);
    if (!photos.length && detail.main_image_url) photos.push({image_url:detail.main_image_url});
    const viewer = $('#item-viewer',area); let photoIndex=0;
    function drawPhoto() {
      viewer.innerHTML = imageMarkup(photos[photoIndex]?.image_url,item.name,'viewer-image') + (photos.length > 1 ? `<button class="arrow prev" type="button" data-i18n-label="Предыдущее фото">‹</button><button class="arrow next" type="button" data-i18n-label="Следующее фото">›</button><div class="dots">${photos.map((_,i)=>`<button class="dot ${i===photoIndex?'active':''}" type="button" aria-label="${i+1}" data-photo="${i}"></button>`).join('')}</div>` : '');
      if(photos.length>1){$('.prev',viewer).onclick=()=>{photoIndex=(photoIndex+photos.length-1)%photos.length;drawPhoto();};$('.next',viewer).onclick=()=>{photoIndex=(photoIndex+1)%photos.length;drawPhoto();};viewer.querySelectorAll('[data-photo]').forEach(button=>button.onclick=()=>{photoIndex=Number(button.dataset.photo);drawPhoto();});}
      translatePage(viewer);
    }
    drawPhoto(); message(notice);
    $('#book-button',area).onclick=()=>{if(!modal.open)return;const target=activeItem();modal.close();openBooking(target,batch,user,load,()=>grid.querySelector(`[data-item-id="${item.id}"]`)?.focus({preventScroll:true}));};
    if(!batch){$('#repair-request',area).onclick=()=>requestDialog(user,activeItem());await mountMedia($('#media-area',area),item.id,user,load);}
  } catch(error){showError(notice,error);}
}
await load();
restoreRequestDraft(user);
