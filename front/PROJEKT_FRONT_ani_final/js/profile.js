import {setText} from './i18n.js';
import {api, query} from './api.js';
import {$, session, profile, message, showError, loanCard, action, readForm, renderMultiFilter} from './ui.js';
import {requestDialog, renderRequests, restoreRequestDraft} from './requests.js';
$('.page-title').hidden = false;
$('.content-wrapper').hidden = false;
const user = await session(true);
let generation = 0;
renderMultiFilter($('#booking-status-filter'), {
  name: 'status',
  emptyLabel: 'Все',
  items: [['reserved','Ожидают выдачи'],['issued','На руках'],['overdue','Просрочены'],['returned','Возвращены'],['cancelled','Отменены']],
});
async function bookings() {
  const current = ++generation, notice = $('#bookings-message'), root = $('#bookings-list');
  root.replaceChildren(); message(notice, 'Загрузка броней…');
  try {
    const items = await api(`/api/bookings/my/?${query(readForm($('#booking-filter')))}`);
    if (current !== generation) return;
    message(notice, items.length ? '' : 'Бронирований пока нет. Выберите предмет в каталоге.');
    for (const item of items) {
      const card = document.createElement('article'); card.className = 'booking-card card'; card.innerHTML = loanCard(item);
      if (item.status === 'reserved') {
        const button = document.createElement('button'); button.className = 'btn-danger'; setText(button, 'Отменить бронь');
        const feedback = document.createElement('p'); feedback.setAttribute('role','status');
        button.onclick = () => action(button, feedback, async () => {
          await api(`/api/bookings/${item.id}/cancel/`, {method:'POST'}); await bookings();
        }); card.append(button, feedback);
      }
      root.append(card);
    }
  } catch (error) { if (current === generation) showError(notice, error); }
}
async function requests() {
  const notice = $('#requests-message'); message(notice, 'Загрузка заявок…');
  const root = $('#requests-list'); root.replaceChildren();
  try {
    const items = await api('/api/requests/');
    // У администратора общий endpoint возвращает заявки всей кафедры.
    if (user.role === 'admin' && items.some(item => !item.user_id)) {
      throw new Error('Не удалось определить владельцев заявок. Обновите страницу позже.');
    }
    const own = user.role === 'admin' ? items.filter(item => item.user_id === user.id) : items;
    renderRequests(root, own); message(notice);
  } catch (error) { showError(notice, error); }
}
if (user) {
  profile(user);
  $('#booking-filter').onsubmit = event => { event.preventDefault(); bookings(); };
  $('#new-request').onclick = () => requestDialog(user, null, requests);
  await Promise.all([bookings(), requests()]);
  restoreRequestDraft(user, requests);
} else {
  $('.page-title').hidden = true;
  $('.content-wrapper').hidden = true;
  document.body.classList.add('guest-profile');
}
