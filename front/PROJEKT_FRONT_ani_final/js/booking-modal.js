import {api} from './api.js';
import {$, escape, imageMarkup, message, showError, closeOnBackdrop} from './ui.js';
import {tr, t, setText, currentLanguage, translatePage} from './i18n.js';
import {playDinoAnimation, playBlockedDinoAnimation, stopDinoAnimation} from './dino-animation.js';
let releaseBooking = () => {};
const isoDay = value => `${value.getFullYear()}-${String(value.getMonth()+1).padStart(2,'0')}-${String(value.getDate()).padStart(2,'0')}`;
export function openBooking(item, batch, user, onChange, onClosed = () => {}) {
  const modal = $('#booking-modal');
  releaseBooking();
  stopDinoAnimation();
  const today = isoDay(new Date());
  let limit = user?.role === 'admin' ? 14 : 3;
  let month = new Date(new Date().getFullYear(), new Date().getMonth(), 1), pending = true, selecting = 'start';
  let accountBlocked = false, verificationFailed = false;
  const blocked = (!batch && ['repair','blacklist','maintenance','written_off'].includes(item.technical_status || item.status));
  modal.innerHTML = `<header><h1 id="booking-dialog-title">${tr('Бронирование')}</h1><p class="subtitle">${tr('Выберите период')}</p><button class="close" id="close-booking" type="button" data-i18n-label="Закрыть">×</button></header>
  <div class="booking-item-info">${imageMarkup(item.main_image_url, item.name, 'booking-img')}<div class="info-text"><h2>${escape(item.name)}</h2><p>${batch ? tr('Доступно {available} из {total}',{available:item.available_quantity,total:item.total_quantity}) : `${tr('Инв. №')} ${escape(item.serial_num)}`}</p></div></div>
  <form id="booking-form"><div class="date-inputs"><label>${tr('Дата получения')}<input id="date-start" type="text" readonly data-i18n-placeholder="Выберите дату"><input name="start_time" type="hidden"></label><label>${tr('Дата возврата')}<input id="date-end" type="text" readonly data-i18n-placeholder="Выберите дату"><input name="due_time" type="hidden"></label></div>
  ${batch ? `<label>${tr('Количество')}<input name="quantity" type="number" min="1" max="${Number(item.total_quantity)}" value="1" required></label>` : ''}
  <div class="calendar-wrapper"><div class="calendar-header"><button type="button" class="cal-arrow" id="cal-prev" data-i18n-label="Предыдущий месяц">‹</button><span id="cal-title"></span><button type="button" class="cal-arrow" id="cal-next" data-i18n-label="Следующий месяц">›</button></div><div class="calendar-grid" id="calendar-days"></div></div>
  <div class="date-summary"><span id="date-duration"></span><span class="available-text">${tr('Доступность проверяется при бронировании')}</span></div>
  <div class="info-box">${tr('Получение и возврат на кафедре. Место и время согласуйте с ответственным после подтверждения.')}<p>${tr('Максимальный срок: {days} календарных дня. Пользователю доступно не более 2 активных броней.',{days:limit})}</p></div>
  <label class="checkbox-label"><input type="checkbox" id="agree-rules" required><span>${tr('С')} <a href="/terms_of_use.pdf" target="_blank" rel="noopener noreferrer">${tr('правилами пользования')}</a>${tr('ознакомлен(а). Обязуюсь вернуть оборудование в срок и в полной комплектации.')}</span></label>
  <p class="form-message" role="status"></p><div class="booking-actions"><button type="button" class="btn-cancel" id="cancel-booking">${tr('Отмена')}</button><button type="submit" class="btn-confirm" id="confirm-booking" disabled>${tr('Подтвердить бронирование')}</button></div></form>`;
  const form = $('#booking-form',modal), start = form.elements.start_time, end = form.elements.due_time;
  const confirm = $('#confirm-booking',form), notice = $('.form-message',form);
  const close = () => { stopDinoAnimation(); modal.close(); }; $('#close-booking',modal).onclick = $('#cancel-booking',modal).onclick = close;
  closeOnBackdrop(modal, close);
  const intervalDates = (item.reserved_intervals || []).map(i => [new Date(i.start_time),new Date(i.due_time)]);
  const periodDays = () => Math.round((Date.parse(end.value)-Date.parse(start.value))/86400000)+1;
  const validPeriod = () => start.value >= today && end.value >= start.value && periodDays() <= limit;
  function update() {
    const displayDate = value => value ? new Date(value+'T12:00:00').toLocaleDateString(currentLanguage(),{day:'numeric',month:'short',year:'numeric'}) : '';
    $('#date-start',form).value=displayDate(start.value);$('#date-end',form).value=displayDate(end.value);
    if (start.value && end.value) setText($('#date-duration',modal),'Период: {start} -> {end}',{start:start.value,end:end.value});
    else setText($('#date-duration',modal),'Даты не выбраны');
    confirm.disabled = pending || blocked || accountBlocked || verificationFailed || !start.value || !end.value || !validPeriod() || !$('#agree-rules',form).checked;
    renderCalendar();
  }
  function renderCalendar() {
    const language = currentLanguage(), grid = $('#calendar-days',modal);
    $('#cal-title',modal).textContent = month.toLocaleDateString(language,{month:'long',year:'numeric'});
    grid.replaceChildren();
    for (let n=0;n<7;n++) { const name=document.createElement('div');name.className='day-name';name.textContent=new Date(2026,0,5+n).toLocaleDateString(language,{weekday:'short'});grid.append(name); }
    for (let n=0;n<(month.getDay()+6)%7;n++) grid.append(document.createElement('div'));
    for (let day=1;day<=new Date(month.getFullYear(),month.getMonth()+1,0).getDate();day++) {
      const value = new Date(month.getFullYear(),month.getMonth(),day), iso = isoDay(value);
      const button = document.createElement('button'); button.type='button';button.className='cal-day';button.textContent=day;button.dataset.date=iso;
      button.setAttribute('aria-label',value.toLocaleDateString(language,{day:'numeric',month:'long',year:'numeric'}));
      button.disabled = iso < today || pending;
      const selected=iso===start.value||iso===end.value;button.classList.toggle('selected',selected);button.setAttribute('aria-pressed',String(selected));
      button.classList.toggle('in-range',Boolean(start.value&&end.value&&iso>start.value&&iso<end.value));
      // API использует [start, due): окончание в 00:00 не занимает следующий день.
      const nextDay = new Date(value.getFullYear(),value.getMonth(),value.getDate()+1);
      const occupied = intervalDates.some(([from,to])=>from<to && from<nextDay && to>value);
      button.classList.toggle('reserved-day',occupied);
      if(occupied) button.title=t('Занятые периоды');
      button.onclick=()=>{ if(selecting==='start'||!start.value||iso<start.value){start.value=iso;end.value='';selecting='end';}else{end.value=iso;selecting='start';}update(); };
      grid.append(button);
    }
  }
  $('#cal-prev',modal).onclick=()=>{month=new Date(month.getFullYear(),month.getMonth()-1,1);renderCalendar();};
  $('#cal-next',modal).onclick=()=>{month=new Date(month.getFullYear(),month.getMonth()+1,1);renderCalendar();};
  $('#date-start',form).onclick=()=>{selecting='start';$('.cal-day:not(:disabled)',form)?.focus();};
  $('#date-end',form).onclick=()=>{selecting='end';$('.cal-day:not(:disabled)',form)?.focus();};
  form.oninput=update;
  function showBlocked(account, overdueLoans = []) {
    accountBlocked=true;pending=true;form.classList.add('booking-blocked');message(notice);update();
    $('#close-booking',modal).focus({preventScroll:true});
    playBlockedDinoAnimation(modal,()=>{
      if(!form.isConnected)return;
      pending=false;notice.classList.add('reason-box');
      message(notice,'Бронирование заблокировано',true);
      const reason=document.createElement('p');
      if(account.blocked_reason)reason.textContent=account.blocked_reason;
      else setText(reason,'Обратитесь на кафедру');
      notice.append(reason);
      if(Array.isArray(overdueLoans)&&overdueLoans.length){
        const list=document.createElement('ul');
        list.className='blocked-overdue-list';
        for(const loan of overdueLoans){
          const li=document.createElement('li');
          const title=document.createElement('strong');
          title.textContent=loan.serial_num ? `${loan.item_name} (${loan.serial_num})` : String(loan.item_name || '');
          const meta=document.createElement('div');
          const due=loan.due_time ? new Date(loan.due_time).toLocaleString(currentLanguage()) : '';
          setText(meta,'Бронь № {id} · вернуть до {due} · просрочено: {days} дн.',{id:loan.booking_id,due,days:loan.overdue_days});
          li.append(title,meta);
          list.append(li);
        }
        notice.append(list);
      }
      update();
    });
  }
  form.onsubmit=async event=>{
    event.preventDefault();
    if(pending||confirm.disabled||!form.reportValidity())return;
    pending=true;confirm.disabled=true;confirm.setAttribute('aria-busy','true');message(notice,'Отправка…');
    try{
      const body={start_time:start.value,due_time:end.value};
      if(batch){body.inventory_batch_id=item.id;body.quantity=Number(form.elements.quantity.value);}else{body.equipment_id=item.id;body.quantity=1;}
      const result=await api('/api/bookings/',{method:'POST',body});
      if(form.isConnected){
        form.innerHTML=`<div class="booking-result" role="status"><p class="booking-confirmation"></p><a href="/profile.html" class="book">${tr('Открыть мои брони')}</a></div>`;
        message($('.booking-confirmation',form),result.detail||'Бронь создана сервером.',false,{},Boolean(result.detail));
        if(modal.open){ $('#close-booking',modal).focus({preventScroll:true}); playDinoAnimation(modal); }
      }
      await onChange();
      if(!modal.open && form.isConnected && document.activeElement===document.body)onClosed();
    }catch(error){
      if(!form.isConnected || !modal.open)return;
      if(error.data?.code==='USER_BLOCKED'){
        showBlocked({is_blocked:true,blocked_reason:error.data.blocked_reason,blocked_at:error.data.blocked_at},error.data.overdue_loans||[]);
        return;
      }
      if([400,403].includes(error.status)){
        try{
          const account=await api('/api/auth/me/',{cache:'no-store'});
          if(!form.isConnected || !modal.open)return;
          if(account.is_blocked===true){showBlocked(account);return;}
        }catch(checkError){if(checkError.status===401)error=checkError;}
      }
      if(form.isConnected && modal.open)showError(notice,error);
    }
    finally{if(!accountBlocked)pending=false;if(confirm.isConnected){confirm.removeAttribute('aria-busy');update();}}
  };
  const onLanguage=()=>{if(form.isConnected&&confirm.isConnected)update();};document.addEventListener('languagechange',onLanguage);
  releaseBooking=()=>document.removeEventListener('languagechange',onLanguage);
  modal.oncancel=stopDinoAnimation;
  modal.onclose=()=>{
    if(modal.open)return;
    stopDinoAnimation();releaseBooking();onClosed();
  };
  translatePage(modal);update();if(!modal.open)modal.showModal();
  message(notice,'Загрузка…');
  // Снимок session() в каталоге мог устареть. Проверяем именно эту попытку.
  api('/api/auth/me/',{cache:'no-store'}).then(account=>{
    if(!form.isConnected || !modal.open)return;
    if(account.is_blocked===true){showBlocked(account);return;}
    limit=account.role==='admin'?14:3;
    message(notice,blocked?'Этот прибор сейчас недоступен для бронирования.':'',blocked);
  }).catch(error=>{
    if(!form.isConnected || !modal.open)return;
    verificationFailed=true;showError(notice,error);
  }).finally(()=>{if(!accountBlocked)pending=false;if(form.isConnected)update();});
}
