import {api} from './api.js';
import {$, escape, isAdmin, imageMarkup, safeURL, action, message, showError} from './ui.js';
export async function mountMedia(root, id, user, onChange = async () => {}) {
  root.innerHTML = '<h3>Фотографии и документы</h3><p class="media-message" role="status">Загрузка файлов…</p><div class="media-content"></div>';
  const notice = $('.media-message', root), content = $('.media-content', root);
  const prefix = `/api/equipment/${id}`;
  async function refresh() {
    const [images, documents] = await Promise.all([api(`${prefix}/images/`), api(`${prefix}/documents/`)]);
    if (!root.isConnected) return;
    content.innerHTML = `<div class="gallery">${images.map(img => `<figure>${imageMarkup(img.image_url, img.caption || 'Фото прибора', 'gallery-image')}<figcaption>${img.is_main ? '<strong>Основное фото</strong>' : ''}${escape(img.caption)}${isAdmin(user) ? `<button data-main="${escape(img.id)}" ${img.is_main ? 'disabled' : ''}>Сделать основным</button><button data-delete-image="${escape(img.id)}">Удалить фото</button>` : ''}</figcaption></figure>`).join('') || '<p>Фотографий пока нет.</p>'}</div><h4>Документы PDF</h4><ul>${documents.map(doc => `<li><a href="${escape(safeURL(doc.file_url))}" target="_blank" rel="noopener">${escape(doc.title || 'Инструкция PDF')}</a>${isAdmin(user) ? ` <button data-delete-document="${escape(doc.id)}">Удалить PDF</button>` : ''}</li>`).join('') || '<li>Документов пока нет.</li>'}</ul>`;
    if (isAdmin(user)) {
      for (const button of content.querySelectorAll('[data-main], [data-delete-image], [data-delete-document]')) button.onclick = () => action(button, notice, async () => {
        if (button.dataset.main) await api(`${prefix}/images/${button.dataset.main}/main/`, {method:'POST'});
        else {
          const image = button.dataset.deleteImage;
          if (!confirm('Удалить этот файл из карточки?')) { message(notice); return; }
          await api(`${prefix}/${image ? 'images' : 'documents'}/${image || button.dataset.deleteDocument}/`, {method:'DELETE'});
        }
        message(notice, 'Изменение сохранено сервером.'); await refresh(); await onChange();
      });
      for (const type of ['images','documents']) {
        const form = document.createElement('form');
        form.innerHTML = `<label>${type === 'images' ? 'Фото JPEG, PNG или WebP (до 5 МиБ)' : 'Документ PDF (до 20 МиБ)'}<input name="file" type="file" required accept="${type === 'images' ? 'image/jpeg,image/png,image/webp' : 'application/pdf'}"></label><button>Загрузить ${type === 'images' ? 'фото' : 'PDF'}</button>`;
        form.onsubmit = event => { event.preventDefault(); action($('button', form), notice, async () => {
          const file = form.elements.file.files[0];
          if (!file) throw new Error('Выберите файл.');
          if (file.size > (type === 'images' ? 5 : 20) * 1024 * 1024) throw new Error('Файл превышает допустимый размер.');
          await api(`${prefix}/${type}/`, {method:'POST', body:new FormData(form)});
          message(notice, 'Файл загружен сервером.'); await refresh(); await onChange();
        }); };
        content.append(form);
      }
    }
  }
  try { await refresh(); message(notice); } catch (error) { showError(notice, error); }
}
