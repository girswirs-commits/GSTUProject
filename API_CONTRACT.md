# Контракт API системы учёта и бронирования оборудования (GSTUProject v2)

Документ описывает спецификацию JSON REST API для взаимодействия фронтенд-приложений (основной веб-интерфейс и другие клиенты) с бэкендом Django.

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
* Вход выполняется браузерным переходом на `/accounts/login/?refresh=1&next=...`.
  Endpoint запускает OIDC Code + PKCE. Обычный `curl -c` к странице входа сам
  не проходит Keycloak и не создаёт авторизованную сессию.
* Все изменяющие запросы передают `X-CSRFToken` из `/api/auth/csrf/`.
  При 401 клиент предлагает повторный вход через `login_url`, сохраняя безопасный
  локальный `next`. Подтверждение полномочий истекает раньше срока Django-сессии.

---

## 2. Стандартные коды ответов и ошибки

Все API эндпоинты возвращают только `application/json` (никакого HTML):

* **`200 OK`** - успешный запрос (получение данных, изменение статуса).
* **`201 Created`** - успешное создание объекта (бронь, заявка).
* **`400 Bad Request`** - ошибка валидации бизнес-правил:
  ```json
  {
    "error": "Bad Request",
    "detail": "Превышен лимит активных бронирований (максимум 2)"
  }
  ```
* **`401 Unauthorized`** - кука `sessionid` отсутствует, просрочена или недействительна:
  ```json
  {
    "error": "Unauthorized",
    "detail": "Требуется авторизация в системе",
    "login_url": "/accounts/login/"
  }
  ```
* **`403 Forbidden`** - пользователь авторизован, но у него нет прав администратора:
  ```json
  {
    "error": "Forbidden",
    "detail": "Доступ разрешён только администраторам кафедры"
  }
  ```
* **`404 Not Found`** - запрашиваемый ресурс (прибор, бронь, заявка) не найден:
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
    "first_name": "Иван",
    "last_name": "Иванов",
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
    "detail": "Сессия успешно завершена",
    "logout_url": "https://keycloak.example/realms/gstu/protocol/openid-connect/logout?..."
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
  * `category_id` (int, опционально; допускается несколько значений через `?category_id=1&category_id=2` или `?category_id=1,2`) - фильтр по ID категории.
  * `status` (string, опционально; допускается несколько значений аналогично) - фильтр по статусу (`available`, `reserved`, `issued`, `repair`, `blacklist`).
  * `search` (string, опционально) - поиск по наименованию или серийному номеру.
  * `group` (`1` / `true`, опционально) - группировка одинаковых моделей `(category_id, name)` по одному представителю.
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
      "instances_count": 2,
      "available_instances_count": 1,
      "created_at": "2026-11-15T20:00:00Z"
    }
  ]
  ```

#### `GET /api/equipment/<id>/`
* **Что делает:** Возвращает карточку прибора, список экземпляров той же модели `(category_id, name)` и список занятых будущих интервалов бронирования для отрисовки календаря доступности.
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
    "instances": [
      {
        "id": 1,
        "serial_num": "MC-STM32-01",
        "status": "available",
        "technical_status": "available",
        "occupancy": "available",
        "condition": "ok",
        "condition_display": "Исправно",
        "is_available": true,
        "reserved_intervals": []
      }
    ],
    "instances_count": 1,
    "available_instances_count": 1,
    "created_at": "2026-11-15T20:00:00Z"
  }
  ```
* **Ошибки:** `404 Not Found`.

#### `GET /api/batches/`
* **Что делает:** Возвращает каталог партий методических руководств и расходников без инвентарных номеров (`app.inventory_batches`).
* **Авторизация:** Публичный.
* **Query-параметры:**
  * `category_id` (int, опционально; поддерживается множественный выбор `?category_id=1&category_id=2` или `?category_id=1,2`)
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
  * `status` (string, опционально: `reserved`, `issued`, `returned`, `overdue`, `cancelled`; поддерживается множественный выбор `?status=reserved&status=issued` или `?status=reserved,issued`).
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
* **Тело запроса (JSON) - Вариант А (Оборудование):**
  ```json
  {
    "equipment_id": 1,
    "start_time": "2026-11-20",
    "due_time": "2026-11-22"
  }
  ```
* **Тело запроса (JSON) - Вариант Б (Партия методичек):**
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
  * `400 Bad Request` - превышен лимит 2 броней, срок более 3 дней (для студентов), интервал уже занят, либо пользователь заблокирован:
    ```json
    {
      "error": "Bad Request",
      "code": "USER_BLOCKED",
      "detail": "Пользователь заблокирован. Создание новых бронирований запрещено.",
      "blocked_reason": "Просрочка возврата по брони #10",
      "blocked_at": "2026-11-23T09:00:00Z",
      "overdue_loans": [
        {
          "booking_id": 10,
          "item_name": "Отладочная плата STM32 Nucleo-F446RE",
          "serial_num": "MC-STM32-01",
          "quantity": 1,
          "due_time": "2026-11-22T18:00:00Z",
          "overdue_days": 1
        }
      ]
    }
    ```
  * `401 Unauthorized` - нет сессии.
  * `404 Not Found` - оборудование с указанным ID не найдено.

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

Все эндпоинты раздела требуют роль **`admin`** и отсутствие блокировки пользователя. При обращении обычного пользователя возвращается **`403 Forbidden`**.

#### `GET /api/manage/loans/`
* **Что делает:** Возвращает журнал всех броней и выдач всей кафедры.
* **Query-параметры:**
  * `status` (string, опционально: `reserved`, `issued`, `returned`, `overdue`, `cancelled`; поддерживается множественный выбор).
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
* **Что делает:** Кнопка «Выдать на руки». Переводит бронь в статус `issued`, фиксирует `actual_issued_at`. Занятость оборудования вычисляется по журналу выдач.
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
* **Что делает:** Список заявок. Обычный пользователь видит только свои заявки, администратор - все заявки кафедры.
* **Query-параметры:**
  * `status` (`pending`, `approved`, `in_progress`, `completed`, `rejected`; поддерживается множественный выбор)
  * `request_type` (`repair`, `new`; поддерживается множественный выбор)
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
      "user_id": "12f888f9-...",
      "user_email": "user@gstu.by",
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
* **Тело запроса (JSON) - Ремонт:**
  ```json
  {
    "request_type": "repair",
    "equipment_id": 3,
    "description": "Поврежден BNC разъем 1 канала"
  }
  ```
* **Тело запроса (JSON) - Закупка нового:**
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


## 4. Правила интегрированного демостенда

### Вход, выход и проверка данных

`/accounts/login/?next=/profile.html` перенаправляет непосредственно в OIDC
Authorization Code + PKCE. Внешний `next` заменяется на `/`. Привязка выполняется
по проверенному `sub`, совпадение email не даёт доступа к существующей записи.
`GET /api/auth/me/` дополнительно возвращает `first_name` и `last_name`.

Все изменения требуют `X-CSRFToken`, полученный через `/api/auth/csrf/`.
Ошибка CSRF возвращает JSON 403. Истёкшее подтверждение OIDC возвращает JSON 401
с `login_url: "/accounts/login/?refresh=1"`. Клиент переходит на `login_url`.
После `POST /api/auth/logout/` клиент переходит на `logout_url`, чтобы завершить
также Keycloak SSO. При отсутствии сохранённого ID token `logout_url` равен `/`.

JSON-тело должно быть объектом. Идентификаторы и quantity - положительные JSON
целые, без преобразования строк, дробей или boolean. `is_blocked` - JSON boolean.
Неизвестное состояние прибора и некорректные даты возвращают 400. Конфликт
ограничений БД возвращает 409; повторный недопустимый переход - 400. Ошибочный
HTTP-метод возвращает JSON 405 с `Allow`.

### Занятость, сроки и остатки

В каталог и карточку прибора добавлены:

- `technical_status`: `available`, `repair` или `blacklist`;
- `occupancy`: `available`, `reserved` (текущий интервал), `issued` (включая overdue);
- `main_image_url`, `images`, `documents` из media API.

`status` сохраняется для совместимости: техническая недоступность имеет
приоритет, иначе он равен `occupancy`. `condition` отражает физическое состояние.
Будущая бронь сама по себе не делает прибор занятым сейчас. `is_available`
описывает текущую доступность; доступность выбранного периода проверяет POST брони.
`reserved_intervals` включает незавершённые выдачи даже после планового срока.

Для прибора `quantity=1`. Нужно указать ровно один из `equipment_id` и
`inventory_batch_id`. Даты `YYYY-MM-DD` означают 09:00 начала и 18:00 окончания
по местному времени приложения. ISO timestamps с offset также поддерживаются.
При создании `due_time` должен быть строго позже текущего времени. Начало
сегодня раньше текущего времени допускается, если окончание ещё впереди.
Срок включает обе календарные даты: максимум 3 дня для user, 14 для admin.
У user максимум 2 активные брони (`reserved`, `issued`, `overdue`).

Досрочная выдача разрешена, выдача после `due_time` запрещена. Выдача требует
исправного доступного по техническому состоянию прибора, незаблокированного
получателя и отсутствия другой незавершённой выдачи этого прибора. Возврат и
отмена не повторяют правила создания и допустимы после блокировки владельца.
Просрочка не меняет физическое состояние на `lost`.

Для партии остаток резервируется сразу при создании брони независимо от периода,
восстанавливается один раз при отмене или возврате. Создание, отмена, выдача,
возврат, автоматические переходы и события журнала фиксируются атомарно.
История защищена связями RESTRICT, журнал недоступен для правок через админку.

### Заявки

Разрешённые переходы:

- `pending -> approved | rejected`;
- `approved -> in_progress | completed | failed | rejected`;
- `in_progress -> completed | failed`.

`completed`, `failed`, `rejected` завершают заявку. Создание или отклонение
заявки не восстанавливает списанный или неисправный прибор. `completed`
восстанавливает исправность только при отсутствии других активных ремонтов.
Состояние `lost` не снимается заявкой на ремонт. Новую заявку на ремонт
списанного или утерянного прибора создать нельзя.

### Дополнительные административные endpoints

Все endpoints ниже требуют admin и отсутствия блокировки.

`GET /api/manage/events/` возвращает массив событий в порядке от новых к старым:
`id`, `action`, `actor: {id,email} | null`, `loan_id`, `target_user_id`,
`target_user: {id,email,first_name,last_name} | null`,
`request_id`, `item_name`, `serial_num`, `group_name`, `previous_status`, `new_status`, `created_at`, `details`.
`actor=null` обозначает планировщик. Фильтры: `action` (поддерживается множественный выбор), `loan_id`, `search`
(исполнитель, действие, пользователь блокировки, учебная группа, наименование или инвентарный номер предмета, название закупаемого предмета). Действия: `created`, `issue`,
`return`, `cancel`, `auto_cancel`, `overdue`, `block`, `unblock`,
`request_created`, `request_status`, `equipment_created`, `equipment_updated`, `equipment_deleted`.

### Управление оборудованием (администратор)

Требует роль `admin`, отсутствие блокировки и `X-CSRFToken`:

* `POST /api/manage/equipment/` — создание прибора (`name`, `serial_num`, `category_id`, опционально `status` из `available|repair|blacklist` и `condition` из `ok|damaged_case|broken|lost`), ответ `201`.
* `PATCH` / `PUT /api/manage/equipment/<id>/` — частичное (`PATCH`) или полное (`PUT`) обновление полей прибора, ответ `200`.
* `DELETE /api/manage/equipment/<id>/` — удаление прибора без истории броней, заявок и медиафайлов (иначе `400`), ответ `200`.

`GET /api/manage/stats/` возвращает:

```json
{
  "counters": {"total_bookings": 10, "active_bookings": 2, "overdue_bookings": 1, "total_equipment": 20},
  "top_equipment": [{"equipment_id": 1, "name": "Прибор", "count": 3}],
  "groups": [{"group_name": "ИТ-31", "total_bookings": 4}],
  "periods": {"counters": "all_time", "groups": "all_time", "top_equipment": "current_month"},
  "top_period_start": "2026-11-01T00:00:00+03:00"
}
```

Топ включает до 10 приборов по числу созданных в текущем местном месяце броней
без отменённых. Остальные счётчики и группы охватывают всю историю.
`overdue_bookings` также учитывает issued с прошедшим сроком до запуска планировщика.

`POST /api/manage/users/import/` принимает multipart `csv_file` и CSRF.
CSV: `email,first_name,last_name,role,group_name`; group_name необязателен,
роль только user, до 5 MiB и 1000 строк, пароли не допускаются.
Ответ 200 или 400: `{success,errors,total,created_django,updated_django,queued,details}`.
Пользователи и задания outbox сохраняются в одной транзакции; HTTP-запросов к
Keycloak внутри импорта нет. Изменение имени также ставит синхронизацию в очередь.

`GET /api/manage/users/sync-jobs/` возвращает последние 100 заданий:
`[{id,user:{id,email},state,attempts,last_error,next_retry,updated_at}]`.
Временный пароль выдаётся отдельной командой `set_initial_password`.

## Фотографии и PDF оборудования

Публичные GET возвращают массив метаданных. Изменения доступны только `admin`
с действующей сессией и CSRF. Загрузка использует multipart/form-data и поле `file`.
Ошибки возвращаются как JSON с кодами 400/401/403/404/405/503.

| Метод | Путь | Результат |
| --- | --- | --- |
| GET / POST | `/api/equipment/{id}/images/` | Массив / созданное фото, 201 |
| DELETE | `/api/equipment/{id}/images/{image_id}/` | Удаление, 204 |
| POST | `/api/equipment/{id}/images/{image_id}/main/` | Основное фото, 200 |
| POST | `/api/equipment/{id}/images/order/` | JSON `{image_ids:[...]}` со всеми ID в нужном порядке, массив 200 |
| GET / POST | `/api/equipment/{id}/documents/` | Массив / созданный документ, 201 |
| DELETE | `/api/equipment/{id}/documents/{document_id}/` | Удаление, 204 |

Фото: `{id,equipment_id,image_url,caption,order_num,file_size,content_type,is_main}`.
Дополнительное поле загрузки `caption`. JPEG/PNG/WebP до 5 МиБ проверяются декодером.
Первое фото становится основным. После удаления основного выбирается следующее.

Документ: `{id,equipment_id,title,file_url,file_size,content_type}`.
Дополнительное поле загрузки `title`. Принимается PDF до 20 МиБ с читаемой структурой,
не менее одной страницы и без шифрования.

`image_url` и `file_url` подписаны на один час. Для обновления ссылки повторите GET.
Bucket закрытый; постоянные ключи доступа и внутренние object keys клиенту не выдаются.
Каталог оборудования включает `main_image_url`, `images` и `documents`.
