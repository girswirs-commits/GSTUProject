# Модуль миграций базы данных: Liquibase Migration

Данный модуль содержит полноценную инфраструктуру миграций **Liquibase** для инициализации и версионирования схемы базы данных PostgreSQL информационной системы учёта и бронирования оборудования кафедры.

---

## 1. Архитектура и описание сущностей (Схема `app`)

Все таблицы создаются изолированно внутри схемы **`app`** (`CREATE SCHEMA IF NOT EXISTS app;`).

```
                              [app.categories]
                                     ▲
             ┌───────────────────────┴───────────────────────┐
             │ (1:N)                                         │ (1:N)
    [app.equipments]                               [app.inventory_batches]
             ▲ (0:1)                                         ▲ (0:1)
             └───────────────────────┬───────────────────────┘
                                     ▼
                            [app.loan_journal]
                                     │ (N:1)
                                     ▼
                                [app.users] (UUID PK)
```

### Детальное описание таблиц:

#### 1.1. `app.users` — Пользователи системы
* **Назначение**: Хранение учётных записей пользователей кафедры (преподаватели и студенты).
* **Особенность**: В качестве **Primary Key** используется колонка **`id UUID`** (связка с Keycloak `sub`).
* **Роли**: Строго две роли: `user` (Пользователь системы — преподаватель или студент, по умолчанию) и `admin` (Администратор-лаборант кафедры).
* **Колонки**:
  * `id` (`UUID`, PK) — уникальный идентификатор пользователя (генерируется через `gen_random_uuid()`).
  * `email` (`VARCHAR(255)`, UNIQUE, NOT NULL) — корпоративная почта (первый приоритет проверки при авторизации).
  * `keycloak_id` (`VARCHAR(64)`, UNIQUE) — внешний ID пользователя в Keycloak (второй приоритет проверки).
  * `role` (`VARCHAR(20)`) — роль в системе (`user` или `admin`).
  * `group_name` (`VARCHAR(50)`) — кафедра, структурное подразделение или учебная группа.
  * `is_blocked` (`BOOLEAN`, DEFAULT FALSE) — флаг запрета создания броней при нарушениях (просрочка > 3 дней или порча).
  * `blocked_reason` (`TEXT`), `blocked_at` (`TIMESTAMPTZ`) — аудит причины и времени блокировки.

#### 1.2. `app.categories` — Категории фонда
* **Назначение**: Классификация имущества кафедры (например, "Проекторы", "Платы микроконтроллеров", "Паяльные станции", "Методические руководства").
* **Колонки**: `id` (`BIGSERIAL`, PK), `name` (`VARCHAR(255)`, UNIQUE, NOT NULL).

#### 1.3. `app.equipments` — Штучное оборудование
* **Назначение**: Учёт конкретных единиц техники, подлежащих строгому индивидуальному инвентарному контролю.
* **Колонки**:
  * `id` (`BIGSERIAL`, PK).
  * `category_id` (`BIGINT`, FK -> `app.categories.id`, `ON DELETE RESTRICT`).
  * `name` (`VARCHAR(255)`, NOT NULL) — наименование (например, "Осциллограф Rigol DS1054Z").
  * `serial_num` (`VARCHAR(255)`, UNIQUE, NOT NULL) — уникальный инвентарный/серийный номер.
  * `status` (`VARCHAR(20)`) — статус: `available` (свободно), `reserved` (забронировано), `issued` (выдано), `repair` (в ремонте), `blacklist` (списано/черный список).
  * `condition` (`VARCHAR(20)`) — физ. состояние: `ok` (исправно), `damaged_case` (поврежден корпус), `broken` (неисправно), `lost` (утеряно).

#### 1.4. `app.inventory_batches` — Партии методичек и материалов
* **Назначение**: Учёт методических пособий, инструкций и расходных материалов без инвентарных номеров с контролем количественного остатка (например, "5 из 10 доступно").
* **Колонки**:
  * `id` (`BIGSERIAL`, PK).
  * `category_id` (`BIGINT`, FK -> `app.categories.id`, `ON DELETE RESTRICT`).
  * `name` (`VARCHAR(255)`, NOT NULL) — наименование методички.
  * `total_quantity` (`INT`, >= 1) — общее количество экземпляров на кафедре.
  * `available_quantity` (`INT`, >= 0) — свободный остаток в наличии.
  * **Ограничение**: `available_quantity <= total_quantity`.

#### 1.5. `app.loan_journal` — Журнал бронирования и выдач
* **Назначение**: Регистрация заявок на бронь, периодов использования и фактических фактов выдачи/возврата.
* **Колонки**:
  * `id` (`BIGSERIAL`, PK).
  * `equipment_id` (`BIGINT`, FK, NULLABLE) — ссылка на штучное оборудование.
  * `inventory_batch_id` (`BIGINT`, FK, NULLABLE) — ссылка на партию методичек.
  * `user_id` (`UUID`, FK -> `app.users.id`, `ON DELETE RESTRICT`) — пользователь-заявитель.
  * `quantity` (`INT`, DEFAULT 1) — количество запрашиваемых единиц (для методичек).
  * `start_time` (`TIMESTAMPTZ`, NOT NULL) — дата и время начала использования (Issues at).
  * `due_time` (`TIMESTAMPTZ`, NOT NULL) — срок сдачи оборудования (Due time).
  * `actual_issued_at` (`TIMESTAMPTZ`, NULLABLE) — фактическая дата выдачи лаборантом.
  * `returned_at` (`TIMESTAMPTZ`, NULLABLE) — фактическая дата возврата на кафедру.
  * `status` (`VARCHAR(20)`) — `reserved`, `issued`, `returned`, `overdue`, `cancelled`.
  * `condition_on_issue`, `condition_on_return` — фиксация состояния при выдаче и возврате.

#### 1.6. `app.equipment_requests` — Заявки на ремонт и закупку оборудования
* **Назначение**: Учёт заявок преподавателей на ремонт неисправного оборудования или закупку новых позиций.
* **Типы заявок (`request_type`)**:
  * `repair` (ремонт) — обязательно указывается ссылка на существующее оборудование `equipment_id`.
  * `new` (закупка нового) — указывается наименование желаемого оборудования `requested_item_name`.
* **Колонки**:
  * `id` (`BIGSERIAL`, PK).
  * `request_type` (`VARCHAR(20)`) — `repair` или `new`.
  * `equipment_id` (`BIGINT`, FK -> `app.equipments.id`, NULLABLE) — ремонтируемый прибор.
  * `requested_item_name` (`VARCHAR(255)`, NULLABLE) — название нового оборудования.
  * `user_id` (`UUID`, FK -> `app.users.id`) — автор заявки (преподаватель).
  * `description` (`TEXT`, NOT NULL) — описание дефекта или обоснование закупки.
  * `status` (`VARCHAR(20)`) — `pending` (на рассмотрении), `approved` (одобрено), `in_progress` (в работе), `completed` (выполнено), `rejected` (отклонено).
  * `admin_comment` (`TEXT`) — комментарий лаборанта/администратора.
  * `resolved_by` (`UUID`, FK -> `app.users.id`) — администратор, закрывший заявку.
  * `created_at`, `resolved_at` — временные метки создания и закрытия.

---

## 2. Ограничения целостности на уровне PostgreSQL (Constraints)

1. **Защита от накладок броней (`ExclusionConstraint`)**:
   Для штучного оборудования (`equipment_id IS NOT NULL`) действует аппаратный запрет PostgreSQL на пересечение диапазонов дат `[start_time, due_time)` для статусов `reserved`, `issued`, `overdue`. Реализовано через расширение `btree_gist`.
2. **Взаимоисключение предмета брони (`CHECK (check_loan_item_xor)`)**:
   В каждой записи `loan_journal` обязательно заполнено **ровно одно** поле: либо `equipment_id`, либо `inventory_batch_id`.
3. **Контроль дат (`CHECK (due_time > start_time)`)**:
   Срок сдачи оборудования обязан быть строго позже даты начала бронирования.

---

## 3. Как запустить и протестировать локально

### Вариант 1. Локальная база и миграции через Docker Compose

В папке модуля подготовлен `docker-compose.yml` с PostgreSQL 16 и Liquibase.
Сначала запустите базу в фоне и дождитесь её готовности, затем отдельно примените миграции:

```bash
# 1. Перейдите в папку модуля
cd liquibase_migration

# 2. Запустите PostgreSQL в фоне и дождитесь успешной проверки готовности
docker compose up -d --wait postgres

# 3. Примените миграции одноразовым запуском Liquibase
docker compose run --rm liquibase

# 4. Убедитесь, что PostgreSQL продолжает работать
docker compose ps
```

Liquibase выполняет `update` и завершается. Код выхода 0 означает успешное применение
миграций либо отсутствие новых изменений. При ненулевом коде проверьте сообщение
об ошибке, прежде чем переходить к проверке таблиц.

Флаг `--abort-on-container-exit` здесь не используется: он останавливает все сервисы
Compose при завершении любого контейнера, включая успешно завершившийся Liquibase.
Поэтому после такой команды PostgreSQL тоже остановлен и команды `docker compose exec`
или подключение через psql/DBeaver не работают. Отдельный запуск базы с `-d`
оставляет её работать в фоне; `run --rm` удаляет только одноразовый контейнер
Liquibase после его завершения.

После успешного завершения Liquibase:
* База данных PostgreSQL будет доступна на порту `localhost:5433` (маппинг 5433:5432).
* Будет создана схема `app`.
* Будут созданы таблицы: `app.users`, `app.categories`, `app.equipments`, `app.inventory_batches`, `app.loan_journal`, `app.equipment_requests`, а также сервисные таблицы `public.databasechangelog` и `public.databasechangeloglock`.

В обоих способах запуска служебная история Liquibase хранится в `public`.
Эта схема уже существует в новой базе PostgreSQL, поэтому Liquibase может создать
свои таблицы до выполнения первого changeset. Бизнес-таблицы создаются в `app`:
каждый SQL-скрипт явно указывает `app` в именах таблиц, а первый changeset создаёт схему.
Значение `defaultSchemaName=public` не переносит бизнес-таблицы из `app`.

#### Проверка созданных таблиц через psql:
```bash
docker compose exec postgres psql -U postgres -d booking_db -c "\dt app.*"
```
или снаружи через локальный psql / DBeaver:
```bash
psql -h localhost -p 5433 -U postgres -d booking_db -c "\dt app.*"
```

Для применения следующих миграций повторите `docker compose run --rm liquibase`.
Если PostgreSQL остановлен, сначала выполните `docker compose up -d --wait postgres`.
Liquibase учитывает уже выполненные changeset и применяет только новые.

Когда закончите работу, остановите базу:

```bash
docker compose stop postgres
```

Данные сохраняются в томе `pg_data` и будут доступны после следующего запуска.

---

### Вариант 2. Запуск Liquibase на уже развёрнутую базу данных

Команды выполняются из папки `liquibase_migration`. Если PostgreSQL уже запущен
локально или на сервере, используйте ту же служебную схему `public`, что и в варианте 1.
Отдельно создавать `app` не требуется: это делает первый changeset.

1. **Отредактируйте параметры подключения** в файле `liquibase.properties`:
   ```properties
   changeLogFile=db.changelog-master.yaml
   url=jdbc:postgresql://<ХОСТ>:<ПОРТ>/<ИМЯ_БД>
   username=<ПОЛЬЗОВАТЕЛЬ>
   password=<ПАРОЛЬ>
   defaultSchemaName=public
   liquibaseSchemaName=public
   ```

   Файл в репозитории настроен на `localhost:5433/booking_db` для CLI на компьютере
   и базы из варианта 1. Для другой базы измените адрес, имя базы и учётные данные.
   Пользователю миграций нужны права создавать служебные таблицы в `public`,
   схему `app` и необходимые расширения. В локальном примере используется `postgres`.

2. **Если CLI Liquibase установлен на компьютере, примените миграции**:
   ```bash
   liquibase --defaults-file=liquibase.properties update
   ```

3. **Для проверки того же файла настроек через контейнер и базу из варианта 1**:
   ```bash
   docker compose run --rm liquibase --defaults-file=/liquibase/changelog/liquibase.properties --search-path=/liquibase/changelog --url=jdbc:postgresql://postgres:5432/booking_db update
   ```

   Внутри сети Compose база доступна как `postgres:5432`, а с компьютера -
   как `localhost:5433`. Поэтому команда переопределяет только URL из properties.
   Используется тот же образ Liquibase 4.28.0, что и в варианте 1. Для другой базы
   укажите URL, доступный именно из контейнера; `localhost` внутри него означает
   сам контейнер, а не компьютер с PostgreSQL.

Оба способа читают одну историю в `public.databasechangelog`: после первого
успешного запуска второй должен сообщить, что новых changeset нет.
Не меняйте `liquibaseSchemaName` при переключении между командами.
Если существующая установка уже хранит историю в другой схеме, простая правка
настройки не переносит её и может запустить миграции повторно. Для такой установки
нужен отдельный план переноса истории; демонстрационный стенд разворачивается на чистой базе.

---

## 4. Структура файлов модуля

```
liquibase_migration/
├── docker-compose.yml              # Поднимает PostgreSQL и запускает накатывание миграций
├── liquibase.properties           # Параметры подключения к целевой БД
├── db.changelog-master.yaml       # Главный мастер-лог (подключает упорядоченные SQL-скрипты)
├── README.md                      # Данная документация
└── changelogs/
    ├── 01-create-schema-and-extensions.sql   # Создание схемы app и расширений (uuid-ossp, btree_gist)
    ├── 02-create-users-table.sql             # Таблица app.users с UUID PK и ролями user/admin
    ├── 03-create-equipment-tables.sql        # Таблицы categories, equipments, inventory_batches
    ├── 04-create-loan-journal-table.sql      # Таблица loan_journal со связкой по UUID к users
    ├── 05-constraints-and-indexes.sql        # ExclusionConstraint (защита от накладок) и индексы
    ├── 06-create-equipment-requests-table.sql # Таблица заявок на ремонт и закупку оборудования
    └── 07-add-s3-media-tables.sql            # Поддержка S3: главное фото, галерея изображений, PDF и аватарки
```

---

## 5. Интеграция с S3-хранилищем (MinIO)

В `docker-compose.yml` встроен сервис **MinIO** — легковесное объектное S3-хранилище:
* **S3 API Endpoint**: `http://localhost:9000` (для бэкенда).
* **MinIO Web Console**: `http://localhost:9001` (логин: `minioadmin`, пароль: `minioadmin`) — интерфейс для просмотра файлов.
* **Бакет**: `booking-media` (автоматически создаётся сервисом `minio_init` с политикой публичного скачивания).

### Связь БД и S3:
1. В S3 хранятся бинарные файлы по пути-ключу: `equipments/<id>/main_<uuid>.jpg` или `equipments/<id>/gallery/<uuid>.jpg`.
2. В PostgreSQL хранятся:
   * `main_image_url` / `image_url` — прямой URL для отображения на фронтенде.
   * `main_image_key` / `file_key` — S3 Object Key для операций удаления и обновления в бакете.
