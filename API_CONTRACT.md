# Контракт API системы учёта и бронирования оборудования (GSTUProject v2)

Документ описывает спецификацию JSON REST API для взаимодействия фронтенд-приложений (SPA, мобильные клиенты, тестовый фронтенд) с бэкендом Django.

---

## 1. Архитектура аутентификации и сессий

### Механизм сессий (Session Cookie):
* В системе используется единая точка входа через **Keycloak OIDC SSO**.
* **Никаких Bearer-токенов в заголовках фронтенд не передаёт вручную.**
* При успешном входе Django создаёт сессию на сервере в PostgreSQL в таблице **`app.django_session`**:

| Поле таблицы `app.django_session` | Содержимое |
| :--- | :--- |
| `session_key` | Случайный 32-символьный строковый ключ, соответствующий значению cookie `sessionid` |
| `session_data` | Сериализованные серверные данные: UUID пользователя, флаги авторизации |
| `expire_date` | Срок действия сессии (в настройках: **10 часов** / 36 000 секунд) |

* Клиенту в HTTP-ответе отправляется заголовок:
  ```http
  Set-Cookie: sessionid=<идентификатор_сессии>; Path=/; HttpOnly; SameSite=Lax
  ```
* Браузер автоматически прикрепляет эту куку во всех последующих запросах к API.
* При вызовах через **JavaScript `fetch` / `axios`** обязательно указывать:
  ```javascript
  fetch('/api/...', {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' }
  })
  ```
* При вызовах через **`curl.exe`**:
  ```powershell
  # Сохранение куки при логине
  curl.exe -c cookies.txt http://localhost:8000/accounts/login/
  
  # Отправка запросов к API с сохраненной сессией
  curl.exe -b cookies.txt http://localhost:8000/api/bookings/my/
  
  # Или передача напрямую переменной sessionid
  $sessionId = 'ВСТАВЬ_ЗНАЧЕНИЕ_SESSIONID'
  curl.exe --include --cookie "sessionid=$sessionId" http://localhost:8000/api/bookings/my/
  ```

---

## 2. Стандартные коды ответов и ошибки

Все API эндпоинты возвращают только `application/json` (никакого HTML):

* **`200 OK`** — успешный запрос (получение данных, изменение статуса).
* **`201 Created`** — успешное создание объекта (бронь, заявка).
* **`400 Bad Request`** — ошибка валидации бизнес-правил:
  ```json
  {
    "error": "Bad Request",
    "detail": "Превышен лимит активных бронирований (максимум 2)"
  }
  ```
* **`401 Unauthorized`** — кука `sessionid` отсутствует, просрочена или недействительна:
  ```json
  {
    "error": "Unauthorized",
    "detail": "Требуется авторизация в системе",
    "login_url": "/accounts/login/"
  }
  ```
* **`403 Forbidden`** — пользователь авторизован, но у него нет прав администратора:
  ```json
  {
    "error": "Forbidden",
    "detail": "Доступ разрешён только администраторам кафедры"
  }
  ```
* **`404 Not Found`** — запрашиваемый ресурс (прибор, бронь, заявка) не найден:
  ```json
  {
    "error": "Not Found",
    "detail": "Оборудование #42 не найдено"
  }
  ```

---

## 3. Спецификация эндпоинтов

### 3.1. Аутентификация и текущий пользователь

#### `GET /api/auth/csrf/`
* **Что делает:** Возвращает CSRF-токен для выполнения небезопасных запросов (`POST`, `PUT`, `DELETE`).
* **Авторизация:** Публичный (кука не требуется).
* **Успешный ответ (200 OK):**
  ```json
  {
    "csrf_token": "aBcDeF12345..."
  }
  ```

#### `GET /api/auth/me/`
* **Что делает:** Возвращает профиль текущего авторизованного пользователя из таблицы `app.users`.
* **Авторизация:** Требуется кука `sessionid`.
* **Успешный ответ (200 OK):**
  ```json
  {
    "id": "12f888f9-7d4e-4e3f-82ea-6b065ed5dcea",
    "email": "admin@gstu.by",
    "keycloak_id": "12f888f9-7d4e-4e3f-82ea-6b065ed5dcea",
    "role": "admin",
    "is_admin": true,
    "group_name": "Кафедра ИТ",
    "is_blocked": false,
    "blocked_reason": null,
    "blocked_at": null,
    "created_at": "2026-11-12T00:00:00Z"
  }
  ```
* **Ошибки:** `401 Unauthorized`.

#### `POST /api/auth/logout/`
* **Что делает:** Инвалидирует сессию в `app.django_session` и завершает сеанс пользователя.
* **Авторизация:** Требуется кука `sessionid`.
* **Успешный ответ (200 OK):**
  ```json
  {
    "status": "ok",
    "detail": "Сессия успешно завершена"
  }
  ```

---

### 3.2. Каталог оборудования и методичек

#### `GET /api/categories/`
* **Что делает:** Возвращает список всех категорий фонда (микроконтроллеры, измерительные приборы, методички и т.д.).
* **Авторизация:** Публичный.
* **Успешный ответ (200 OK):**
  ```json
  [
    {
      "id": 1,
      "name": "Микроконтроллеры и платы",
      "created_at": "2026-11-15T20:00:00Z"
    }
  ]
  ```

#### `GET /api/equipment/`
* **Что делает:** Возвращает каталог штучного оборудования с инвентарными/серийными номерами (`app.equipments`).
* **Авторизация:** Публичный.
* **Query-параметры:**
  * `category_id` (int, опционально) — фильтр по ID категории.
  * `status` (string, опционально) — фильтр по статусу (`available`, `reserved`, `issued`, `repair`, `blacklist`).
  * `search` (string, опционально) — поиск по наименованию или серийному номеру.
* **Успешный ответ (200 OK):**
  ```json
  [
    {
      "id": 1,
      "name": "Отладочная плата STM32 Nucleo-F446RE",
      "serial_num": "MC-STM32-01",
      "category_id": 1,
      "category_name": "Микроконтроллеры и платы",
      "status": "available",
      "status_display": "Доступно",
      "condition": "ok",
      "condition_display": "Исправно",
      "is_available": true,
      "created_at": "2026-11-15T20:00:00Z"
    }
  ]
  ```

#### `GET /api/equipment/<id>/`
* **Что делает:** Возвращает карточку прибора и список занятых будущих интервалов бронирования для отрисовки календаря доступности.
* **Авторизация:** Публичный.
* **Успешный ответ (200 OK):**
  ```json
  {
    "id": 1,
    "name": "Отладочная плата STM32 Nucleo-F446RE",
    "serial_num": "MC-STM32-01",
    "category": {
      "id": 1,
      "name": "Микроконтроллеры и платы"
    },
    "status": "available",
    "status_display": "Доступно",
    "condition": "ok",
    "condition_display": "Исправно",
    "is_available": true,
    "reserved_intervals": [
      {
        "start_time": "2026-11-20T09:00:00Z",
        "due_time": "2026-11-22T18:00:00Z",
        "status": "reserved"
      }
    ],
    "created_at": "2026-11-15T20:00:00Z"
  }
  ```
* **Ошибки:** `404 Not Found`.

#### `GET /api/batches/`
* **Что делает:** Возвращает каталог партий методических руководств и расходников без инвентарных номеров (`app.inventory_batches`).
* **Авторизация:** Публичный.
* **Query-параметры:**
  * `category_id` (int, опционально)
  * `search` (string, опционально)
* **Успешный ответ (200 OK):**
  ```json
  [
    {
      "id": 1,
      "name": "Методические указания к лабораторным работам по курсу МПС",
      "category_id": 6,
      "category_name": "Методические руководства",
      "total_quantity": 25,
      "available_quantity": 25,
      "created_at": "2026-11-15T20:00:00Z"
    }
  ]
  ```

---

### 3.3. Бронирование оборудования (Студент / Пользователь)

#### `GET /api/bookings/my/`
* **Что делает:** Возвращает историю и активные бронирования текущего пользователя (`app.loan_journal`).
* **Авторизация:** Требуется кука `sessionid`.
* **Query-параметры:**
  * `status` (string, опционально: `reserved`, `issued`, `returned`, `overdue`, `cancelled`).
* **Успешный ответ (200 OK):**
  ```json
  [
    {
      "id": 10,
      "item_type": "equipment",
      "item_name": "Отладочная плата STM32 Nucleo-F446RE",
      "serial_num": "MC-STM32-01",
      "quantity": 1,
      "start_time": "2026-11-20T09:00:00Z",
      "due_time": "2026-11-22T18:00:00Z",
      "actual_issued_at": null,
      "returned_at": null,
      "status": "reserved",
      "status_display": "Забронировано (ожидает получения)",
      "created_at": "2026-11-16T00:00:00Z"
    }
  ]
  ```
* **Ошибки:** `401 Unauthorized`.

#### `POST /api/bookings/`
* **Что делает:** Оформляет бронирование штучного оборудования или методички.
* **Авторизация:** Требуется кука `sessionid`.
* **Тело запроса (JSON) — Вариант А (Оборудование):**
  ```json
  {
    "equipment_id": 1,
    "start_time": "2026-11-20",
    "due_time": "2026-11-22"
  }
  ```
* **Тело запроса (JSON) — Вариант Б (Партия методичек):**
  ```json
  {
    "inventory_batch_id": 1,
    "quantity": 2,
    "start_time": "2026-11-20T09:00:00Z",
    "due_time": "2026-11-22T18:00:00Z"
  }
  ```
* **Успешный ответ (201 Created):**
  ```json
  {
    "status": "success",
    "detail": "Успешно забронировано: Отладочная плата STM32 Nucleo-F446RE",
    "booking": {
      "id": 12,
      "item_name": "Отладочная плата STM32 Nucleo-F446RE",
      "quantity": 1,
      "start_time": "2026-11-20T09:00:00Z",
      "due_time": "2026-11-22T18:00:00Z",
      "booking_status": "reserved"
    }
  }
  ```
* **Ошибки:**
  * `400 Bad Request` — превышен лимит 2 броней, срок более 3 дней (для студентов), пользователь заблокирован или интервал уже занят.
  * `401 Unauthorized` — нет сессии.
  * `404 Not Found` — оборудование с указанным ID не найдено.

#### `POST /api/bookings/<id>/cancel/`
* **Что делает:** Отменяет бронь пользователем до момента фактической выдачи.
* **Авторизация:** Требуется кука `sessionid` (автор брони или администратор).
* **Успешный ответ (200 OK):**
  ```json
  {
    "status": "success",
    "detail": "Бронирование #12 успешно отменено",
    "booking_id": 12,
    "booking_status": "cancelled"
  }
  ```
* **Ошибки:** `400 Bad Request` (прибор уже выдан на руки), `403 Forbidden` (чужая бронь).

---

### 3.4. Управление выдачей (Лаборант / Администратор)

Все эндпоинты раздела требуют роль **`admin`** (`is_staff`). При обращении обычного пользователя возвращается **`403 Forbidden`**.

#### `GET /api/manage/loans/`
* **Что делает:** Возвращает журнал всех броней и выдач всей кафедры.
* **Query-параметры:**
  * `status` (string, опционально: `reserved`, `issued`, `returned`, `overdue`, `cancelled`).
  * `search` (string, опционально: поиск по email студента, группе, наименованию или инвентарнику).
* **Успешный ответ (200 OK):**
  ```json
  [
    {
      "id": 12,
      "user": {
        "id": "12f888f9-...",
        "email": "student@gstu.by",
        "group_name": "ИТ-31",
        "role": "user",
        "is_blocked": false
      },
      "item_type": "equipment",
      "item_id": 1,
      "item_name": "Отладочная плата STM32 Nucleo-F446RE",
      "serial_num": "MC-STM32-01",
      "quantity": 1,
      "start_time": "2026-11-20T09:00:00Z",
      "due_time": "2026-11-22T18:00:00Z",
      "actual_issued_at": null,
      "returned_at": null,
      "status": "reserved",
      "status_display": "Забронировано (ожидает получения)",
      "condition_on_issue": null,
      "condition_on_return": null,
      "created_at": "2026-11-16T00:00:00Z"
    }
  ]
  ```

#### `POST /api/manage/loans/<id>/issue/`
* **Что делает:** Кнопка «Выдать на руки». Переводит бронь в статус `issued`, фиксирует `actual_issued_at` и меняет статус оборудования на `issued`.
* **Тело запроса (JSON, опционально):**
  ```json
  {
    "condition_on_issue": "ok"
  }
  ```
* **Успешный ответ (200 OK):**
  ```json
  {
    "status": "success",
    "detail": "Оборудование по брони #12 успешно выдано на руки",
    "booking_id": 12,
    "booking_status": "issued",
    "actual_issued_at": "2026-11-20T10:15:00Z"
  }
  ```

#### `POST /api/manage/loans/<id>/return/`
* **Что делает:** Кнопка «Принять возврат». Переводит бронь в `returned`, фиксирует `returned_at` и состояние. При неисправности автоматически меняет статус оборудования на `repair` или `blacklist`.
* **Тело запроса (JSON):**
  ```json
  {
    "condition_on_return": "ok"
  }
  ```
  *(варианты condition_on_return: `ok`, `damaged_case`, `broken`, `lost`)*
* **Успешный ответ (200 OK):**
  ```json
  {
    "status": "success",
    "detail": "Возврат по брони #12 успешно принят",
    "booking_id": 12,
    "booking_status": "returned",
    "returned_at": "2026-11-22T16:30:00Z",
    "condition_on_return": "ok"
  }
  ```

#### `POST /api/manage/users/<uuid>/block/`
* **Что делает:** Ручная блокировка или снятие блокировки пользователя.
* **Тело запроса (JSON):**
  ```json
  {
    "is_blocked": true,
    "blocked_reason": "Нарушение сроков возврата оборудования"
  }
  ```
* **Успешный ответ (200 OK):**
  ```json
  {
    "status": "success",
    "detail": "Пользователь student@gstu.by успешно заблокирован",
    "user_id": "12f888f9-...",
    "is_blocked": true,
    "blocked_reason": "Нарушение сроков возврата оборудования"
  }
  ```

#### `GET /api/manage/users/`
* **Что делает:** Список пользователей кафедры с фильтрацией по статусу блокировки и группе.
* **Query-параметры:** `is_blocked=true|false`, `search`.

---

### 3.5. Заявки на ремонт и закупку (`app.equipment_requests`)

#### `GET /api/requests/`
* **Что делает:** Список заявок. Обычный пользователь видит только свои заявки, администратор — все заявки кафедры.
* **Query-параметры:**
  * `status` (`pending`, `approved`, `in_progress`, `completed`, `rejected`)
  * `request_type` (`repair`, `new`)
* **Успешный ответ (200 OK):**
  ```json
  [
    {
      "id": 1,
      "request_type": "repair",
      "request_type_display": "Ремонт существующего",
      "equipment_id": 3,
      "equipment_name": "Цифровой осциллограф Rigol DS1054Z",
      "equipment_serial": "INS-RIG-01",
      "requested_item_name": null,
      "title": "Цифровой осциллограф Rigol DS1054Z",
      "user_email": "teacher@gstu.by",
      "user_group": "Кафедра ИТ",
      "description": "Поврежден входной BNC разъем канала 1",
      "status": "pending",
      "status_display": "На рассмотрении",
      "admin_comment": null,
      "resolved_by": null,
      "created_at": "2026-11-16T10:00:00Z",
      "resolved_at": null
    }
  ]
  ```

#### `POST /api/requests/`
* **Что делает:** Создание новой заявки преподавателем или студентом.
* **Тело запроса (JSON) — Ремонт:**
  ```json
  {
    "request_type": "repair",
    "equipment_id": 3,
    "description": "Поврежден BNC разъем 1 канала"
  }
  ```
* **Тело запроса (JSON) — Закупка нового:**
  ```json
  {
    "request_type": "new",
    "requested_item_name": "Логический анализатор 16ch 100MHz",
    "description": "Необходим для стендов по курсу МПС"
  }
  ```
* **Успешный ответ (201 Created):**
  ```json
  {
    "status": "success",
    "detail": "Заявка успешно зарегистрирована",
    "request": {
      "id": 2,
      "request_type": "repair",
      "title": "Цифровой осциллограф Rigol DS1054Z",
      "status": "pending",
      "created_at": "2026-11-16T10:30:00Z"
    }
  }
  ```

#### `POST /api/requests/<id>/resolve/`
* **Что делает:** Рассмотрение заявки администратором (роль `admin`).
* **Тело запроса (JSON):**
  ```json
  {
    "status": "approved",
    "admin_comment": "Заказ запчастей отправлен в снабжение"
  }
  ```
  *(статусы: `approved`, `in_progress`, `completed`, `rejected`)*
* **Успешный ответ (200 OK):**
  ```json
  {
    "status": "success",
    "detail": "Заявка #2 переведена в статус \"Одобрено\"",
    "request_id": 2,
    "request_status": "approved",
    "admin_comment": "Заказ запчастей отправлен в снабжение",
    "resolved_at": "2026-11-16T11:00:00Z"
  }
  ```
