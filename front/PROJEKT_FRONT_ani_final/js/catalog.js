import {tr, setText, translatePage} from './i18n.js';
import {openBooking} from './booking-modal.js';
import {api, query} from './api.js';
import {$, escape, session, message, showError, imageMarkup, dialog, dateMarkup, occupancy, technical, conditionLabel} from './ui.js';
import {mountMedia} from './media.js';
import {requestDialog} from './requests.js';
let kind = 'equipment', generation = 0;
const user = await session();
const filter = $('#catalog-filter'), grid = $('#cards-container'), notice = $('#catalog-message');
filter.elements.search.value = new URLSearchParams(location.search).get('search') || '';
$('#header-search').value = filter.elements.search.value;
$('#header-search').form.onsubmit = event => { event.preventDefault(); filter.elements.search.value = $('#header-search').value; load(); };
try {
  const categories = await api('/api/categories/');
  filter.elements.category_id.insertAdjacentHTML('beforeend', categories.map(c => `<option value="${escape(c.id)}">${escape(c.name)}</option>`).join(''));
} catch (error) { showError($('#session-message'), error); }
filter.onsubmit = event => { event.preventDefault(); load(); };
document.querySelectorAll('[data-kind]').forEach(button => button.onclick = () => {
  kind = button.dataset.kind; setText($('#catalog-heading'),kind==='equipment'?'Оборудование':'Методические материалы');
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
    message(notice, items.length ? 'Найдено: {count}' : 'По этим условиям ничего не найдено. Измените фильтры.',false,{count:items.length});
    for (const item of items) {
      const card = document.createElement('article'); card.className = 'card';
      const batch = selectedKind === 'batches';
      card.innerHTML = `${imageMarkup(item.main_image_url, item.name)}<div class="card-category">${escape(item.category_name)}</div><h4>${escape(item.name)}</h4>${batch ? `<p>${tr('Доступно {available} из {total}',{available:item.available_quantity,total:item.total_quantity})}</p>` : `<p class="card-desc">${tr('Инв. №')} ${escape(item.serial_num)}<br>${tr('Состояние')}: ${conditionLabel(item)}${item.technical_status ? ` · ${technical(item)}` : ''}</p><p class="status ${item.occupancy === 'available' || item.status === 'available' ? 'green' : 'orange'}">${tr('Занятость')}: ${occupancy(item)}</p>`}<button class="book-btn"><span data-i18n="Забронировать">Забронировать</span></button>`;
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
    const area = $('#item-detail', modal);
    area.innerHTML = `<div class="cols"><section><div class="viewer" id="item-viewer"></div><h2>${tr(batch ? 'Количество' : 'Прибор')}</h2><table class="equipment"><tbody>${batch ? `<tr><td>${tr('Доступно {available} из {total}',{available:item.available_quantity,total:item.total_quantity})}</td></tr>` : `<tr><th>${tr('Инв. №')}</th><td>${escape(detail.serial_num)}</td></tr><tr><th>${tr('Состояние')}</th><td>${conditionLabel(detail)}${detail.technical_status ? ` · ${technical(detail)}` : ''}</td></tr><tr><th>${tr('Занятость сейчас')}</th><td>${occupancy(detail)}</td></tr>`}</tbody></table>${!batch ? `<h2>${tr('Занятые периоды')}</h2><ul class="reserved-intervals">${(detail.reserved_intervals || []).map(i=>`<li>${dateMarkup(i.start_time)} -> ${dateMarkup(i.due_time)}</li>`).join('') || `<li>${tr('Запланированных броней нет')}</li>`}</ul>` : ''}</section><section><h2>${tr('Описание')}</h2>${detail.description ? `<p class="desc">${escape(detail.description)}</p>` : ''}<p class="desc">${escape(detail.category?.name || detail.category_name || '')}</p><aside class="warning">${tr('Выданный прибор остаётся на руках до регистрации возврата. Доступность выбранного периода проверяется сервером при бронировании.')}</aside><p class="picked">${batch ? tr('Количество') : tr('Инв. №')} ${escape(batch ? item.total_quantity : detail.serial_num)}</p><button class="book" id="book-button">${tr('Забронировать')}</button>${!batch ? `<button class="book-btn" id="repair-request">${tr('Сообщить о неисправности')}</button>` : ''}</section></div>${!batch ? '<section id="media-area" class="media-block"></section>' : ''}`;
    const photos = (detail.images || []).filter(image=>image.image_url);
    if (!photos.length && detail.main_image_url) photos.push({image_url:detail.main_image_url});
    const viewer = $('#item-viewer',area); let photoIndex=0;
    function drawPhoto() {
      viewer.innerHTML = imageMarkup(photos[photoIndex]?.image_url,item.name,'viewer-image') + (photos.length > 1 ? `<button class="arrow prev" type="button" data-i18n-label="Предыдущее фото">‹</button><button class="arrow next" type="button" data-i18n-label="Следующее фото">›</button><div class="dots">${photos.map((_,i)=>`<button class="dot ${i===photoIndex?'active':''}" type="button" aria-label="${i+1}" data-photo="${i}"></button>`).join('')}</div>` : '');
      if(photos.length>1){$('.prev',viewer).onclick=()=>{photoIndex=(photoIndex+photos.length-1)%photos.length;drawPhoto();};$('.next',viewer).onclick=()=>{photoIndex=(photoIndex+1)%photos.length;drawPhoto();};viewer.querySelectorAll('[data-photo]').forEach(button=>button.onclick=()=>{photoIndex=Number(button.dataset.photo);drawPhoto();});}
      translatePage(viewer);
    }
    drawPhoto(); message(notice);
    $('#book-button',area).onclick=()=>{if(!modal.open)return;modal.close();openBooking(detail,batch,user,load,()=>grid.querySelector(`[data-item-id="${item.id}"]`)?.focus({preventScroll:true}));};
    if(!batch){$('#repair-request',area).onclick=()=>requestDialog(user,item);await mountMedia($('#media-area',area),item.id,user,load);}
  } catch(error){showError(notice,error);}
}
await load();
