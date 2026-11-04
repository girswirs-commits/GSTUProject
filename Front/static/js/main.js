/**
 * Главный скрипт для фронтенда (клиентской части сайта).
 * Отвечает за удобные мелочи в браузере:
 * - плавное исчезновение всплывающих уведомлений,
 * - автоподсчет дней в форме бронирования при выборе дат,
 * - всплывающие окна с подтверждением для важных действий (например, отмены брони).
 */

document.addEventListener('DOMContentLoaded', () => {
  // 1. Автоматическое скрытие всплывающих уведомлений (алертов) через 7 секунд
  const alerts = document.querySelectorAll('.alert');
  alerts.forEach(alert => {
    setTimeout(() => {
      // Плавно делаем уведомление прозрачным и сдвигаем чуть вверх
      alert.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
      alert.style.opacity = '0';
      alert.style.transform = 'translateY(-10px)';
      // Через 400 мс (когда анимация закончилась) полностью удаляем элемент из верстки
      setTimeout(() => alert.remove(), 400);
    }, 7000);
  });

  // 2. Удобный выбор дат в форме бронирования
  const startDateInput = document.getElementById('id_start_date');
  const endDateInput = document.getElementById('id_end_date');
  const durationNotice = document.getElementById('booking-duration-notice');

  if (startDateInput && endDateInput) {
    // Функция пересчета количества дней между датами
    function updateDuration() {
      if (!startDateInput.value || !endDateInput.value) return;

      const start = new Date(startDateInput.value);
      const end = new Date(endDateInput.value);

      // Если дату окончания выбрали раньше начала — предупреждаем красным цветом
      if (end < start) {
        if (durationNotice) {
          durationNotice.textContent = 'Ошибка: дата окончания не может быть раньше даты начала!';
          durationNotice.className = 'form-help text-danger';
        }
        return;
      }

      // Считаем разницу в миллисекундах и переводим в дни (включая день старта)
      const diffTime = Math.abs(end - start);
      const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24)) + 1;

      // Показываем пользователю, сколько дней он выбрал
      if (durationNotice) {
        durationNotice.textContent = `Выбранный срок аренды: ${diffDays} календарных дня(ей).`;
        durationNotice.className = 'form-help text-muted';
      }
    }

    // Когда меняют дату начала — дата окончания не может быть раньше нее
    startDateInput.addEventListener('change', () => {
      endDateInput.min = startDateInput.value;
      if (endDateInput.value && endDateInput.value < startDateInput.value) {
        endDateInput.value = startDateInput.value;
      }
      updateDuration();
    });

    // Когда меняют дату окончания — просто пересчитываем дни
    endDateInput.addEventListener('change', updateDuration);
  }

  // 3. Подтверждение опасных действий (например, кнопки с атрибутом data-confirm="Точно удалить?")
  const confirmElements = document.querySelectorAll('[data-confirm]');
  confirmElements.forEach(el => {
    el.addEventListener('click', (e) => {
      const msg = el.getAttribute('data-confirm') || 'Вы уверены, что хотите выполнить это действие?';
      // Если пользователь нажал "Отмена" в браузере — отменяем переход по ссылке или отправку формы
      if (!confirm(msg)) {
        e.preventDefault();
      }
    });
  });
});
