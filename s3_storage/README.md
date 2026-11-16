# Модуль интеграции S3-хранилища (MinIO / AWS S3) и базы данных

Данный модуль реализует архитектуру хранения медиафайлов (фотографии оборудования, галерея ракурсов, PDF-документация, аватарки) с использованием S3-совместимого объектного хранилища **MinIO** и реляционной СУБД **PostgreSQL** (схема `app`).

---

## 1. Архитектура: Как связываются БД и S3

### Почему не BLOB в базе данных?
Бинарные файлы (JPG, PNG, PDF) **не хранятся** внутри PostgreSQL, так как это приводит к раздуванию базы, деградации производительности индексов и медленным бэкапам.

### Принцип работы через ссылки и S3-ключи:
```
                      [ Клиент / Фронтенд ]
                                │
          ┌─────────────────────┴─────────────────────┐
          │ (1. POST файл)                            │ (5. GET прямой URL)
          ▼                                           ▼
[ Django REST API ]                          [ MinIO S3 Storage ]
   (Валидация, UUID)                           (Бакет: booking-media)
          │                                           ▲
          ├───────────────────────────────────────────┤
          │ (2. PUT файл в бакет)                     │
          │ (3. Получение file_key и file_url)        │
          ▼                                           │
[ PostgreSQL (Схема app) ] ───────────────────────────┘
   (4. Сохранение URL и S3-ключа)
```

### В базе данных хранятся два ключевых поля:
1. **`file_key` (S3 Object Key)** — относительный путь к объекту внутри бакета (например: `equipments/12/main/a1b2c3.jpg`).  
   *По этому ключу бэкенд находит и физически удаляет файл из S3 при замене или удалении.*
2. **`image_url` / `file_url`** — полный прямой URL для фронтенда (`http://localhost:9000/booking-media/equipments/12/main/a1b2c3.jpg`).

---

## 2. Инфраструктура в Docker Compose

В `docker-compose.yml` модуля миграций добавлены сервисы:

1. **`minio`** — сервер S3-хранилища:
   * **S3 API**: `http://localhost:9000` (для бэкенда).
   * **MinIO Console (Web UI)**: `http://localhost:9001` (логин: `minioadmin`, пароль: `minioadmin`).
2. **`minio_init`** — контейнер инициализации на базе `minio/mc`:
   * Автоматически при первом запуске создаёт бакет `booking-media`.
   * Устанавливает политику публичного чтения (`download policy`), позволяя фронтенду отображать изображения без авторизационных токенов.

---

## 3. Изменения в схеме базы данных (Liquibase Migration #7)

Файл миграции: `changelogs/07-add-s3-media-tables.sql`

1. **`app.equipments` (расширение)**:
   * `main_image_url TEXT` — прямая ссылка на главное фото прибора.
   * `main_image_key VARCHAR(512)` — S3 Object Key для управления файлом.
2. **`app.equipment_images` (новая таблица — Галерея ракурсов)**:
   * `id BIGSERIAL PRIMARY KEY`
   * `equipment_id BIGINT REFERENCES app.equipments(id) ON DELETE CASCADE`
   * `image_url TEXT NOT NULL`, `file_key VARCHAR(512) NOT NULL`
   * `caption VARCHAR(255)` — текстовая подпись к фото («Вид сзади», «Разъёмы»)
   * `order_num INT DEFAULT 0` — порядок в карусели
   * `file_size INT`, `content_type VARCHAR(100)`
3. **`app.equipment_documents` (новая таблица — PDF-документация)**:
   * `id BIGSERIAL PRIMARY KEY`
   * `equipment_id BIGINT REFERENCES app.equipments(id) ON DELETE CASCADE`
   * `title VARCHAR(255) NOT NULL` — наименование документа («Паспорт изделия»)
   * `file_url TEXT NOT NULL`, `file_key VARCHAR(512) NOT NULL`
   * `file_size INT`, `content_type VARCHAR(100) DEFAULT 'application/pdf'`
4. **`app.users` (расширение)**:
   * `avatar_url TEXT`, `avatar_key VARCHAR(512)` — аватарка пользователя в S3.

---

## 4. Спецификация REST API

Базовый путь: `/api/equipments/`

### 4.1. Основное фото оборудования

#### Загрузка / замена основного фото
* **Метод**: `POST /api/equipments/{id}/main-photo/`
* **Content-Type**: `multipart/form-data`
* **Параметры**: `file` (файл изображения JPG/PNG/WEBP)
* **Поведение**: Если у прибора уже было главное фото, старый файл автоматически удаляется из S3.
* **Ответ (200 OK)**:
  ```json
  {
    "message": "Основное фото оборудования успешно сохранено в S3",
    "main_image_url": "http://localhost:9000/booking-media/equipments/1/main/98a7b6c5.jpg",
    "main_image_key": "equipments/1/main/98a7b6c5.jpg",
    "file_size": 245120
  }
  ```

#### Удаление основного фото
* **Метод**: `DELETE /api/equipments/{id}/main-photo/`
* **Поведение**: Удаляет файл из S3 и обнуляет поля `main_image_url` и `main_image_key` в БД.
* **Ответ (200 OK)**:
  ```json
  {
    "message": "Основное фото успешно удалено из БД и S3-хранилища"
  }
  ```

---

### 4.2. Галерея фотографий оборудования

#### Просмотр всех фото галереи
* **Метод**: `GET /api/equipments/{id}/gallery/`
* **Ответ (200 OK)**:
  ```json
  [
    {
      "id": 1,
      "equipment": 1,
      "image_url": "http://localhost:9000/booking-media/equipments/1/gallery/abc123.jpg",
      "caption": "Передняя панель управления",
      "order_num": 1,
      "created_at": "2026-11-16T10:00:00Z"
    }
  ]
  ```

#### Добавление фото в галерею
* **Метод**: `POST /api/equipments/{id}/gallery/`
* **Content-Type**: `multipart/form-data`
* **Параметры**:
  * `file` (файл изображения, обязательно)
  * `caption` (текст подписи, опционально)
  * `order_num` (числовой порядок, опционально)
* **Ответ (201 Created)**: возвращает созданный объект `image`.

#### Удаление фото из галереи
* **Метод**: `DELETE /api/equipments/{id}/gallery/{image_id}/`
* **Поведение**: Физически удаляет файл из S3-бакета и удаляет запись из таблицы `app.equipment_images`.

---

### 4.3. Документы и руководства (PDF)

#### Просмотр документов прибора
* **Метод**: `GET /api/equipments/{id}/documents/`

#### Загрузка документа (PDF)
* **Метод**: `POST /api/equipments/{id}/documents/`
* **Content-Type**: `multipart/form-data`
* **Параметры**:
  * `file` (PDF-файл)
  * `title` (Название, напр. "Руководство по эксплуатации Rigol")
* **Ответ (201 Created)**.

#### Удаление документа
* **Метод**: `DELETE /api/equipments/{id}/documents/{doc_id}/`

---

## 5. Как запустить и протестировать

### Шаг 1. Запуск инфраструктуры (PostgreSQL + MinIO + Liquibase)
```bash
cd liquibase_migration
docker compose up -d
```
После запуска:
* База данных PostgreSQL доступна на `localhost:5433` (или `5432`).
* Liquibase накатит все 7 миграций (включая таблицы S3-медиа).
* MinIO Web Console доступна в браузере по адресу: **`http://localhost:9001`** (логин `minioadmin` / пароль `minioadmin`).

### Шаг 2. Запуск демонстрационного скрипта
```bash
python s3_storage/demo_upload_test.py
```
Скрипт проверит генерацию ключей, валидацию типов, загрузку и удаление тестовых медиафайлов.
