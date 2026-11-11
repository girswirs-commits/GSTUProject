# GSTUProject — Система учёта и бронирования оборудования ИТ-кафедры

Веб-система для онлайн-бронирования лабораторного оборудования кафедры студентами и сотрудниками с централизованной авторизацией через **Keycloak 26 (OIDC SSO)** и базой данных **PostgreSQL 16**.

---

## 🚀 Быстрый запуск

Все сервисы запускаются одной командой через Docker Compose:

```bash
# 1. Создать файл настроек из шаблона (если ещё не создан)
copy .env.example .env   # для Windows (на Linux: cp .env.example .env)

# 2. Запустить проект
docker compose up --build -d
```

---

## 🔗 Ссылки и учётные записи

| Раздел | Ссылка |
| :--- | :--- |
| **Каталог оборудования (Главная)** | [http://localhost:8000/](http://localhost:8000/) |
| **Вход в систему (Keycloak SSO)** | [http://localhost:8000/accounts/login/](http://localhost:8000/accounts/login/) |
| **Личный кабинет / Мои брони** | [http://localhost:8000/bookings/my/](http://localhost:8000/bookings/my/) |
| **Управление выдачей (Лаборант)** | [http://localhost:8000/bookings/manage/](http://localhost:8000/bookings/manage/) |
| **Импорт пользователей из CSV** | [http://localhost:8000/csv/upload/](http://localhost:8000/csv/upload/) |
| **Django Admin** | [http://localhost:8000/admin/](http://localhost:8000/admin/) |
| **Консоль Keycloak** | [http://localhost:8080/admin/](http://localhost:8080/admin/) |

### Авторизация и доступ:

* **Вход и регистрация:** осуществляются через единую систему аутентификации Keycloak (кнопка «Войти» на сайте). Новые пользователи регистрируются самостоятельно или импортируются через CSV.
* **Мастер-панель Keycloak:** [http://localhost:8080/admin/](http://localhost:8080/admin/) (логин: `admin`, пароль: `admin`). Здесь администратор управляет ролями пользователей (`admin` / `user`) и настройками почты.
* **Администратор системы:** пользователь с ролью `admin` получает доступ к управлению бронированиями, импорту CSV и Django Admin.

---

## 🛠 Технологический стек

* **Бэкенд:** Python 3.12, Django 6.1.3, Gunicorn
* **СУБД:** PostgreSQL 16 (`btree_gist` + `ExclusionConstraint` для аппаратной защиты от накладок брони)
* **Авторизация:** Keycloak 26.1 (OpenID Connect / OIDC, JWT RS256, Single Sign-Out)
* **Фоновые задачи:** APScheduler (ночная автоотмена невостребованных броней в 00:05 и блокировка должников в 00:10)
* **Фронтенд:** Django Templates, Vanilla JS, чистый адаптивный CSS3 (без сторонних фреймворков и CDN)
* **Инфраструктура:** Docker & Docker Compose

---

## 👥 Роли и возможности

### Студент (`user`):
* Просмотр каталога и доступности оборудования.
* Онлайн-бронирование техники на срок **до 3 дней** (не более 2 активных броней одновременно).
* Просмотр и отмена своих бронирований в личном кабинете.
* Подача заявок на закупку или ремонт оборудования.

### Лаборант / Администратор (`admin`):
* Журнал выдачи оборудования: кнопки в один клик **«Выдать на руки»** и **«Принять возврат»**.
* Управление каталогом приборов и категориями через Django Admin.
* Массовый импорт пользователей кафедры из CSV с автосозданием аккаунтов в Keycloak.
* Рассмотрение заявок студентов на закупку/ремонт.
* Бронирование оборудования на срок до 14 дней.

---

## 📁 Структура проекта

```text
GSTUProject/
├── docker-compose.yml              # Описание контейнеров: PostgreSQL, Keycloak, Django
├── .env.example                    # Образец настроек окружения
├── users_sample.csv                # Шаблон CSV для импорта пользователей
├── test_users_to_upload.csv        # Готовый файл с тестовыми пользователями для проверки
├── init-scripts/01-init.sql        # Инициализация БД PostgreSQL и btree_gist
├── keycloak/realm-export.json      # Настройки реалма Keycloak 'gstu'
│
├── Front/                          # Фронтенд
│   ├── static/                     # Стили (style.css) и скрипты (main.js)
│   └── templates/                  # HTML-шаблоны страниц
│
└── Back/                           # Бэкенд на Django
    ├── accounts/                   # Пользователи, профили, роли, OIDC-бэкенд
    ├── equipment/                  # Оборудование, категории, заявки
    ├── bookings/                   # Бронирование с проверкой пересечений дат
    ├── notifications/              # Планировщик фоновых задач APScheduler
    ├── keycloak_sync/              # Клиент Keycloak Admin REST API
    └── csv_import/                 # Загрузка и обработка CSV-файлов
```

---

## 💻 Полезные команды

```bash
# Пакетная синхронизация пользователей Django с Keycloak:
docker compose exec web python manage.py sync_users

# Просмотр логов:
docker compose logs -f web
docker compose logs -f keycloak

# Перезапуск сервисов:
docker compose restart

# Остановка:
docker compose down

# ПОЛНЫЙ сброс базы данных до начального состояния:
docker compose down -v && docker compose up -d
```
