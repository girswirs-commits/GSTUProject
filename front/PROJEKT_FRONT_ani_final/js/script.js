import { MANUALS } from '../data/manuals.js';

// ============================================================
// ПЕРЕВОДЫ (i18n)
// ============================================================
const translations = {
  ru: {
    search_placeholder: "Поиск оборудования",
    profile_name: "Алексей",
    location_title: "Получение на кафедре",
    location_desc: "Расположение и режим работы уточните у ответственного",
    location_link: "Контакты кафедры ↗",
    catalog_title: "Каталог",
    tab_equipment: "Оборудование",
    tab_materials: "Методические материалы",
    filter_peripherals: "Периферия и датчики",
    filter_microcontrollers: "Микроконтроллеры и отладочные платы",
    filter_multimedia: "Мультимедиа и оптика",
    filter_tools: "Инструменты и монтаж",
    filter_network: "Сетевое оборудование",
    popular_title: "Популярное оборудование",
    popular_count: "5 моделей",
    request_title: "Не нашли нужное оборудование?",
    request_desc: "Расскажите о своей задаче — оставьте запрос в Google-форме.",
    footer_text: "© 2026 ГГТУ",
    btn_book: "Забронировать",
    // профиль
    profile_title: "Личный кабинет",
    profile_subtitle: "Ваши бронирования и данные студенческого билета",
    profile_role: "Студент",
    profile_group: "ИТП-31",
    ticket_label: "Студенческий билет",
    ticket_number: "№ 230184",
    help_title: "Нужна помощь?",
    help_text: "По вопросам выдачи и возврата обратитесь к ответственному на кафедре.",
    bookings_title: "Действующие брони",
    history_title: "История бронирований",
    history_last: "Последние 3 брони",
    contact: "Связаться",
    cancel: "Отменить бронь",
    status_expired: "• Срок возврата истёк",
    status_active: "• Ожидает получения",
    status_returned: "• Возвращено",
  },
  en: {
    search_placeholder: "Search equipment",
    profile_name: "Alexey",
    location_title: "Pick up at the department",
    location_desc: "Please check the location and working hours with the responsible person",
    location_link: "Department contacts ↗",
    catalog_title: "Catalog",
    tab_equipment: "Equipment",
    tab_materials: "Methodical materials",
    filter_peripherals: "Peripherals and sensors",
    filter_microcontrollers: "Microcontrollers and dev boards",
    filter_multimedia: "Multimedia and optics",
    filter_tools: "Tools and installation",
    filter_network: "Network equipment",
    popular_title: "Popular equipment",
    popular_count: "5 models",
    request_title: "Didn't find what you were looking for?",
    request_desc: "Tell us about your task — leave a request in the form.",
    footer_text: "© 2026 GSTU",
    btn_book: "Book",
    profile_title: "Personal account",
    profile_subtitle: "Your bookings and student ID data",
    profile_role: "Student",
    profile_group: "ITP-31",
    ticket_label: "Student ID",
    ticket_number: "№ 230184",
    help_title: "Need help?",
    help_text: "For pickup and return questions, contact the responsible person at the department.",
    bookings_title: "Active bookings",
    history_title: "Booking history",
    history_last: "Last 3 bookings",
    contact: "Contact",
    cancel: "Cancel booking",
    status_expired: "• Return overdue",
    status_active: "• Awaiting pickup",
    status_returned: "• Returned",
  },
  be: {
    search_placeholder: "Пошук абсталявання",
    profile_name: "Эрэн",
    location_title: "Атрыманне на кафедры",
    location_desc: "Месцазнаходжанне і рэжым працы ўдакладніце ў адказнага",
    location_link: "Кантакты кафедры ↗",
    catalog_title: "Каталог",
    tab_equipment: "Абсталяванне",
    tab_materials: "Метадычныя матэрыялы",
    filter_peripherals: "Перыферыя і датчыкі",
    filter_microcontrollers: "Мікракантролеры і адладкавыя платы",
    filter_multimedia: "Мультымедыя і оптыка",
    filter_tools: "Інструменты і мантаж",
    filter_network: "Сеткавае абсталяванне",
    popular_title: "Папулярнае абсталяванне",
    popular_count: "5 мадэляў",
    request_title: "Не знайшлі патрэбнае абсталяванне?",
    request_desc: "Раскажыце пра сваю задачу — пакіньце запыт у форме.",
    footer_text: "© 2026 ГДТУ",
    btn_book: "Забраніраваць",
    profile_title: "Асабісты кабінет",
    profile_subtitle: "Вашыя браніраванні і даныя студэнцкага білета",
    profile_role: "Студэнт",
    profile_group: "ІТП-31",
    ticket_label: "Студэнцкі білет",
    ticket_number: "№ 230184",
    help_title: "Патрэбна дапамога?",
    help_text: "Па пытаннях выдачы і вяртання звярніцеся да адказнага на кафедры.",
    bookings_title: "Дзеючыя браніраванні",
    history_title: "Гісторыя браніраванняў",
    history_last: "Апошнія 3 браніраванні",
    contact: "Звязацца",
    cancel: "Адмяніць браніраванне",
    status_expired: "• Тэрмін вяртання скончаны",
    status_active: "• Чакае атрымання",
    status_returned: "• Вернута",
  },
  fr: {
    search_placeholder: "Rechercher du matériel",
    profile_name: "Alexis",
    location_title: "Retrait au département",
    location_desc: "Veuillez vérifier l'emplacement et les heures d'ouverture auprès du responsable",
    location_link: "Contacts du département ↗",
    catalog_title: "Catalogue",
    tab_equipment: "Matériel",
    tab_materials: "Supports méthodologiques",
    filter_peripherals: "Périphériques et capteurs",
    filter_microcontrollers: "Microcontrôleurs et cartes de développement",
    filter_multimedia: "Multimédia et optique",
    filter_tools: "Outils et installation",
    filter_network: "Matériel réseau",
    popular_title: "Matériel populaire",
    popular_count: "5 modèles",
    request_title: "Vous n'avez pas trouvé ce que vous cherchiez ?",
    request_desc: "Parlez-nous de votre tâche — laissez une demande dans le formulaire.",
    footer_text: "© 2026 GGTU",
    btn_book: "Réserver",
    profile_title: "Compte personnel",
    profile_subtitle: "Vos réservations et données de carte étudiante",
    profile_role: "Étudiant",
    profile_group: "ITP-31",
    ticket_label: "Carte étudiante",
    ticket_number: "№ 230184",
    help_title: "Besoin d'aide ?",
    help_text: "Pour les questions de retrait et de retour, contactez le responsable du département.",
    bookings_title: "Réservations actives",
    history_title: "Historique des réservations",
    history_last: "3 dernières réservations",
    contact: "Contacter",
    cancel: "Annuler la réservation",
    status_expired: "• Retour en retard",
    status_active: "• En attente de retrait",
    status_returned: "• Retourné",
  }
};

// ============================================================
// ПЕРЕВОД СТРАНИЦЫ
// ============================================================
function translatePage(lang) {
  const dict = translations[lang] || translations.ru;

  // 1. Обычный текст
  document.querySelectorAll('[data-i18n]').forEach(el => {
    const key = el.getAttribute('data-i18n');
    if (dict[key]) el.textContent = dict[key];
  });

  // 2. Placeholder'ы
  document.querySelectorAll('[data-i18n-placeholder]').forEach(el => {
    const key = el.getAttribute('data-i18n-placeholder');
    if (dict[key]) el.setAttribute('placeholder', dict[key]);
  });

  // 3. alt у картинок
  document.querySelectorAll('[data-i18n-alt]').forEach(el => {
    const key = el.getAttribute('data-i18n-alt');
    if (dict[key]) el.setAttribute('alt', dict[key]);
  });

  // 4. Сохраняем выбор
  try { localStorage.setItem('selectedLanguage', lang); } catch (e) {}

  // 5. Обновляем lang у <html>
  document.documentElement.lang = lang;
}

// ============================================================
// ЯЗЫКОВОЕ МЕНЮ + ВОССТАНОВЛЕНИЕ ЯЗЫКА
// ============================================================
document.addEventListener('DOMContentLoaded', () => {
  const dropdown = document.getElementById('languageDropdown');
  const currentLangBtn = document.getElementById('currentLangBtn');
  const langMenu = document.getElementById('langMenu');
  const currentFlag = document.getElementById('currentFlagImg');

  if (dropdown && currentLangBtn && langMenu) {
    currentLangBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      langMenu.classList.toggle('show');
      currentLangBtn.setAttribute('aria-expanded', langMenu.classList.contains('show'));
    });

    document.querySelectorAll('.lang-option').forEach(option => {
      option.addEventListener('click', () => {
        const selectedLang = option.getAttribute('data-lang');
        const flagInOption = option.querySelector('.flag');
        if (currentFlag && flagInOption) currentFlag.src = flagInOption.src;

        langMenu.classList.remove('show');
        currentLangBtn.setAttribute('aria-expanded', 'false');
        translatePage(selectedLang);
      });
    });

    document.addEventListener('click', (e) => {
      if (!dropdown.contains(e.target)) {
        langMenu.classList.remove('show');
        currentLangBtn.setAttribute('aria-expanded', 'false');
      }
    });
  }

  // Восстановление языка при загрузке
  let savedLang = 'ru';
  try { savedLang = localStorage.getItem('selectedLanguage') || 'ru'; } catch (e) {}
  translatePage(savedLang);

  // Обновляем флаг на кнопке, если сохранён не русский
  if (currentFlag && savedLang !== 'ru') {
    const savedFlagOption = document.querySelector(`.lang-option[data-lang="${savedLang}"] .flag`);
    if (savedFlagOption) currentFlag.src = savedFlagOption.src;
  }
});

// ============================================================
// ТЕМА (с сохранением в localStorage)
// ============================================================
const themeToggle = document.getElementById('themeToggle');

if (themeToggle) {
  // 1. Восстановление темы при загрузке
  try {
    const savedTheme = localStorage.getItem('theme');
    if (savedTheme === 'dark') {
      document.body.classList.add('dark-theme');
      themeToggle.classList.add('dark'); // Включаем ползунок
    } else {
      document.body.classList.remove('dark-theme');
      themeToggle.classList.remove('dark');
    }
  } catch (e) {}

  // 2. Обработка клика
  themeToggle.addEventListener('click', function () {
    this.classList.toggle('dark');
    document.body.classList.toggle('dark-theme');
    
    // Сохраняем выбор
    try {
      localStorage.setItem('theme',
        document.body.classList.contains('dark-theme') ? 'dark' : 'light');
    } catch (e) {}
  });
}

// ============================================================
// ПЕРЕКЛЮЧЕНИЕ ВКЛАДОК И ФИЛЬТРОВ
// ============================================================
const tabs = document.querySelectorAll('.tab');
const sections = document.querySelectorAll('.tab-content');

tabs.forEach(tab => {
  tab.addEventListener('click', () => {
    const isActive = tab.classList.contains('active');
    const targetId = tab.id === 'btn-equipment' ? 'section-equipment' : 'section-materials';
    const targetSection = document.getElementById(targetId);
    const targetFilters = tab.id === 'btn-equipment' ? document.getElementById('filters-panel') : document.getElementById('method-filters');

    if (!isActive) {
      // ПЕРВЫЙ КЛИК: Переключаем вкладку
      tabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');

      sections.forEach(s => s.classList.remove('active'));
      if (targetSection) targetSection.classList.add('active');

      // При переключении скрываем ВСЕ фильтры
      document.getElementById('filters-panel').classList.add('hidden-filters');
      document.getElementById('method-filters').classList.add('hidden-filters');
    } else {
      // ВТОРОЙ КЛИК: Показываем/скрываем фильтры текущей вкладки
      if (targetFilters) {
        if (targetFilters.classList.contains('hidden-filters')) {
          targetFilters.classList.remove('hidden-filters');
          targetFilters.classList.add('show-animation');
          setTimeout(() => targetFilters.classList.remove('show-animation'), 400);
        } else {
          targetFilters.classList.add('hidden-filters');
        }
      }
    }
  });
});

// ============================================================
// КАРТОЧКИ КАТАЛОГА (только index.html)
// ============================================================
const cardsContainer = document.getElementById('cards-container');

function EquipmentCard(id, image, type, name, description, numberOfAvailable, statusClass = 'green') {
  return { id, image, type, name, description, numberOfAvailable, statusClass };
}

const equipmentCards = [
  EquipmentCard(1, 'image/all_oborudovanie/plati/Arduino_Uno_R3/Arduino_Uno_R3.png', 'Микроконтроллеры', 'Arduino Uno R3',
    'Arduino Uno R3 — это компактная плата-микроконтроллер для обучения электронике и создания прототипов электронных устройств.',
    '● 2 из 5 доступны', 'green'),
  EquipmentCard(2, 'image/all_oborudovanie/plati/Arduino_Mega_2560/Arduino_Mega_2560.png', 'Микроконтроллеры', 'Arduino Mega 2560',
    'Arduino Mega 2560 — это более мощная версия платы Arduino Uno, созданная для сложных и масштабных проектов.',
    '● 1 из 3 доступен', 'green'),
  EquipmentCard(3, 'image/all_oborudovanie/plati/NodeMCU_ESP8266/NodeMCU_ESP8266.png', 'Микроконтроллеры', 'NodeMCU ESP8266',
    'NodeMCU ESP8266 — это платформа для создания устройств интернета вещей (IoT), основанная на микроконтроллере ESP8266.',
    '● Доступен с 6 октября', 'orange'),
  EquipmentCard(4, 'image/all_oborudovanie/plati/STM32_Nucleo_F401RE/STM32_Nucleo_F401RE.png', 'Микроконтроллеры', 'STM32 Nucleo F401RE',
    'STM32 Nucleo F401RE — это отладочная плата на 32-разрядном ARM-процессоре представляющая собой гибкую платформу.',
    '● 3 из 4 доступны', 'green'),
  EquipmentCard(5, 'image/all_oborudovanie/plati/STM32_Nucleo_F401RE/STM32_Nucleo_F401RE.png', 'Микроконтроллеры', 'STM32 Nucleo F401RE',
    'STM32 Nucleo F401RE — это отладочная плата на 32-разрядном ARM-процессоре представляющая собой гибкую платформу.',
    '● 3 из 4 доступны', 'green'),
];

function renderCards(cardsArray) {
  if (!cardsContainer) return;
  cardsContainer.innerHTML = '';

  cardsArray.forEach(card => {
    const el = document.createElement('div');
    el.className = 'card';
    el.innerHTML = `
      <img src="${card.image}" alt="${card.name}" class="card-img">
      <p class="card-category">${card.type}</p>
      <h4>${card.name}</h4>
      <p class="card-desc">${card.description}</p>
      <p class="status ${card.statusClass}">${card.numberOfAvailable}</p>
      <button class="book-btn" data-i18n="btn_book" data-equipment="${card.name}">Забронировать</button>
    `;
    cardsContainer.appendChild(el);
  });

  // Переводим динамически созданные элементы
  let currentLang = 'ru';
  try { currentLang = localStorage.getItem('selectedLanguage') || 'ru'; } catch (e) {}
  translatePage(currentLang);
}

renderCards(equipmentCards);

// ============================================================
// КАРТОЧКИ МЕТОДИЧЕК (Автоматическая генерация)
// ============================================================
const methodsContainer = document.querySelector('#section-materials .cards-grid');

function renderMethods() {
  if (!methodsContainer) return;
  methodsContainer.innerHTML = '';

  Object.keys(MANUALS).forEach(key => {
    const item = MANUALS[key];
    const el = document.createElement('div');
    el.className = 'card';
    
    el.innerHTML = `
      <img src="${item.image}" alt="${item.title}" class="card-img" style="object-fit: contain; background: #f8f9fa;">
      
      <p class="card-category">${item.category}</p>
      <h4>${item.title}</h4>
      
      <!-- margin-top: auto прижимает этот блок к самому низу карточки -->
      <div style="margin-top: auto; margin-bottom: 15px;">
        <p style="margin: 0 0 5px 0; font-size: 13px; color: #666;">${item.author}</p>
        <p style="margin: 0; font-size: 12px; color: #888;">${item.publication} г. · PDF</p>
      </div>
      
      <button class="book-btn method-btn" data-method="${key}">Подробнее</button>
    `;
    methodsContainer.appendChild(el);
  });
}

renderMethods();