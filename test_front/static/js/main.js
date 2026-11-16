/**
 * Главный скрипт для фронтенда (клиентской части сайта).
 * Отвечает за:
 * - плавное исчезновение всплывающих уведомлений,
 * - автоподсчет дней в форме бронирования при выборе дат,
 * - всплывающие окна с подтверждением для важных действий,
 * - готовый клиент window.GSTU_API для взаимодействия с JSON API через sessionid.
 */

document.addEventListener('DOMContentLoaded', () => {
  // 1. Автоматическое скрытие всплывающих уведомлений (алертов) через 7 секунд
  const alerts = document.querySelectorAll('.alert');
  alerts.forEach(alert => {
    setTimeout(() => {
      alert.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
      alert.style.opacity = '0';
      alert.style.transform = 'translateY(-10px)';
      setTimeout(() => alert.remove(), 400);
    }, 7000);
  });

  // 2. Удобный выбор дат в форме бронирования
  const startDateInput = document.getElementById('id_start_date');
  const endDateInput = document.getElementById('id_end_date');
  const durationNotice = document.getElementById('booking-duration-notice');

  if (startDateInput && endDateInput) {
    function updateDuration() {
      if (!startDateInput.value || !endDateInput.value) return;

      const start = new Date(startDateInput.value);
      const end = new Date(endDateInput.value);

      if (end < start) {
        if (durationNotice) {
          durationNotice.textContent = 'Ошибка: дата окончания не может быть раньше даты начала!';
          durationNotice.className = 'form-help text-danger';
        }
        return;
      }

      const diffTime = Math.abs(end - start);
      const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24)) + 1;

      if (durationNotice) {
        durationNotice.textContent = `Выбранный срок аренды: ${diffDays} календарных дня(ей).`;
        durationNotice.className = 'form-help text-muted';
      }
    }

    startDateInput.addEventListener('change', () => {
      endDateInput.min = startDateInput.value;
      if (endDateInput.value && endDateInput.value < startDateInput.value) {
        endDateInput.value = startDateInput.value;
      }
      updateDuration();
    });

    endDateInput.addEventListener('change', updateDuration);
  }

  // 3. Подтверждение опасных действий (data-confirm)
  const confirmElements = document.querySelectorAll('[data-confirm]');
  confirmElements.forEach(el => {
    el.addEventListener('click', (e) => {
      const msg = el.getAttribute('data-confirm') || 'Вы уверены, что хотите выполнить это действие?';
      if (!confirm(msg)) {
        e.preventDefault();
      }
    });
  });
});

/**
 * Глобальный клиент GSTU_API для SPA и фронтендеров:
 * Все запросы автоматически передают cookie sessionid (credentials: 'include').
 */
window.GSTU_API = {
  async getCsrf() {
    try {
      const res = await fetch('/api/auth/csrf/', { credentials: 'include' });
      const data = await res.json();
      return data.csrf_token;
    } catch (e) {
      console.warn('Не удалось получить CSRF токен через API:', e);
      return '';
    }
  },

  async getMe() {
    const res = await fetch('/api/auth/me/', { credentials: 'include' });
    return await res.json();
  },

  async getCategories() {
    const res = await fetch('/api/categories/', { credentials: 'include' });
    return await res.json();
  },

  async getEquipment(params = {}) {
    const query = new URLSearchParams(params).toString();
    const res = await fetch(`/api/equipment/?${query}`, { credentials: 'include' });
    return await res.json();
  },

  async getEquipmentDetail(id) {
    const res = await fetch(`/api/equipment/${id}/`, { credentials: 'include' });
    return await res.json();
  },

  async getBatches(params = {}) {
    const query = new URLSearchParams(params).toString();
    const res = await fetch(`/api/batches/?${query}`, { credentials: 'include' });
    return await res.json();
  },

  async getMyBookings(params = {}) {
    const query = new URLSearchParams(params).toString();
    const res = await fetch(`/api/bookings/my/?${query}`, { credentials: 'include' });
    return await res.json();
  },

  async createBooking(data) {
    const csrf = await this.getCsrf();
    const res = await fetch('/api/bookings/', {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': csrf
      },
      body: JSON.stringify(data)
    });
    return await res.json();
  },

  async cancelBooking(bookingId) {
    const csrf = await this.getCsrf();
    const res = await fetch(`/api/bookings/${bookingId}/cancel/`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'X-CSRFToken': csrf }
    });
    return await res.json();
  },

  async getRequests(params = {}) {
    const query = new URLSearchParams(params).toString();
    const res = await fetch(`/api/requests/?${query}`, { credentials: 'include' });
    return await res.json();
  },

  async createRequest(data) {
    const csrf = await this.getCsrf();
    const res = await fetch('/api/requests/', {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': csrf
      },
      body: JSON.stringify(data)
    });
    return await res.json();
  }
};
