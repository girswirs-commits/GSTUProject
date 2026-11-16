--liquibase formatted sql
--changeset system:07-add-s3-media-tables
--comment: Добавление поддержки S3-хранилища: ссылки на основное фото, галерею изображений, PDF-документы и аватарки пользователей

-- 1. Расширение таблицы оборудования (app.equipments) основным изображением
ALTER TABLE app.equipments
    ADD COLUMN IF NOT EXISTS main_image_url TEXT,
    ADD COLUMN IF NOT EXISTS main_image_key VARCHAR(512);

COMMENT ON COLUMN app.equipments.main_image_url IS 'Прямая ссылка (URL) на основную фотографию прибора в S3 для отображения на фронтенде';
COMMENT ON COLUMN app.equipments.main_image_key IS 'S3 Object Key основного изображения (например: equipments/42/main_abc123.jpg) для удаления/замены в бакете';


-- 2. Таблица галереи фотографий оборудования (app.equipment_images)
CREATE TABLE IF NOT EXISTS app.equipment_images (
    id BIGSERIAL PRIMARY KEY,
    
    -- Ссылка на оборудование (при удалении оборудования удаляются и все связанные фото в БД)
    equipment_id BIGINT NOT NULL REFERENCES app.equipments(id) ON DELETE CASCADE,
    
    -- Публичный URL для просмотра фото фронтендом
    image_url TEXT NOT NULL,
    
    -- S3-ключ объекта в бакете для управления и удаления
    file_key VARCHAR(512) NOT NULL,
    
    -- Подпись / текстовое описание ракурса (например, 'Вид сзади', 'Панель управления')
    caption VARCHAR(255),
    
    -- Порядковый номер для сортировки в карусели/галерее
    order_num INT NOT NULL DEFAULT 0,
    
    -- Размер файла в байтах
    file_size INT,
    
    -- MIME-тип контента (image/jpeg, image/png, image/webp)
    content_type VARCHAR(100) DEFAULT 'image/jpeg',
    
    -- Дата и время добавления фото в галерею
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE app.equipment_images IS 'Галерея дополнительных фотографий оборудования, хранящихся в S3';
COMMENT ON COLUMN app.equipment_images.id IS 'Первичный ключ фотографии';
COMMENT ON COLUMN app.equipment_images.equipment_id IS 'Внешний ключ на оборудование (app.equipments)';
COMMENT ON COLUMN app.equipment_images.image_url IS 'Прямая ссылка на просмотр фото в S3';
COMMENT ON COLUMN app.equipment_images.file_key IS 'Ключ объекта внутри S3 бакета';
COMMENT ON COLUMN app.equipment_images.caption IS 'Текстовая подпись к фотографии';
COMMENT ON COLUMN app.equipment_images.order_num IS 'Порядковый номер для правильного отображения в карусели';

-- Индексы для быстрой выборки галереи по ID оборудования
CREATE INDEX IF NOT EXISTS idx_equipment_images_equipment_id 
    ON app.equipment_images (equipment_id, order_num);


-- 3. Таблица PDF-документов и технической документации (app.equipment_documents)
CREATE TABLE IF NOT EXISTS app.equipment_documents (
    id BIGSERIAL PRIMARY KEY,
    
    -- Ссылка на оборудование
    equipment_id BIGINT NOT NULL REFERENCES app.equipments(id) ON DELETE CASCADE,
    
    -- Название документа (например: 'Руководство пользователя', 'Паспорт прибора', 'Акт поверки')
    title VARCHAR(255) NOT NULL,
    
    -- Ссылка на скачивание/просмотр документа в S3
    file_url TEXT NOT NULL,
    
    -- S3-ключ объекта в бакете
    file_key VARCHAR(512) NOT NULL,
    
    -- Размер файла в байтах
    file_size INT,
    
    -- MIME-тип документа (application/pdf)
    content_type VARCHAR(100) DEFAULT 'application/pdf',
    
    -- Дата и время загрузки документа
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE app.equipment_documents IS 'Файлы технической документации (PDF, паспорта, инструкции), прикреплённые к оборудованию';
COMMENT ON COLUMN app.equipment_documents.id IS 'Первичный ключ документа';
COMMENT ON COLUMN app.equipment_documents.equipment_id IS 'Внешний ключ на оборудование (app.equipments)';
COMMENT ON COLUMN app.equipment_documents.title IS 'Название документа';
COMMENT ON COLUMN app.equipment_documents.file_url IS 'Ссылка на просмотр/скачивание документа в S3';
COMMENT ON COLUMN app.equipment_documents.file_key IS 'Ключ объекта в S3 бакете';

CREATE INDEX IF NOT EXISTS idx_equipment_documents_equipment_id 
    ON app.equipment_documents (equipment_id);


-- 4. Расширение таблицы пользователей (app.users) ссылкой на аватарку в S3
ALTER TABLE app.users
    ADD COLUMN IF NOT EXISTS avatar_url TEXT,
    ADD COLUMN IF NOT EXISTS avatar_key VARCHAR(512);

COMMENT ON COLUMN app.users.avatar_url IS 'Прямая ссылка (URL) на аватарку профиля пользователя в S3';
COMMENT ON COLUMN app.users.avatar_key IS 'S3 Object Key аватарки в бакете';
