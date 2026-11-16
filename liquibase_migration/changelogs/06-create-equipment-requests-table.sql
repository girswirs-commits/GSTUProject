--liquibase formatted sql
--changeset system:06-create-equipment-requests-table
--comment: Создание таблицы заявок на ремонт существующего или закупку нового оборудования (app.equipment_requests)

CREATE TABLE IF NOT EXISTS app.equipment_requests (
    id BIGSERIAL PRIMARY KEY,
    
    -- Тип заявки: 'repair' (ремонт существующего) или 'new' (закупка нового оборудования)
    request_type VARCHAR(20) NOT NULL CHECK (request_type IN ('repair', 'new')),
    
    -- Ссылка на существующее оборудование (обязательно для repair, NULL для new)
    equipment_id BIGINT REFERENCES app.equipments(id) ON DELETE RESTRICT,
    
    -- Название оборудования (для заявки на новое оборудование, когда equipment_id IS NULL)
    requested_item_name VARCHAR(255),
    
    -- Преподаватель/пользователь, создавший заявку (FK по UUID к app.users)
    user_id UUID NOT NULL REFERENCES app.users(id) ON DELETE RESTRICT,
    
    -- Описание проблемы (для ремонта) или обоснование необходимости (для нового оборудования)
    description TEXT NOT NULL,
    
    -- Статус рассмотрения заявки
    status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'in_progress', 'completed', 'failed', 'rejected')),
    
    -- Комментарий администратора/лаборанта по заявке (причина отказа или детали ремонта)
    admin_comment TEXT,
    
    -- Администратор, обработавший заявку
    resolved_by UUID REFERENCES app.users(id) ON DELETE SET NULL,
    
    -- Временные метки
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMPTZ,
    
    -- Ограничение целостности:
    -- Для заявки на ремонт обязательно указание конкретного equipment_id
    -- Для заявки на новое оборудование обязательно указание requested_item_name
    CONSTRAINT check_request_type_fields CHECK (
        (request_type = 'repair' AND equipment_id IS NOT NULL) OR
        (request_type = 'new' AND requested_item_name IS NOT NULL)
    )
);

-- Описание сущности и её колонок в каталоге PostgreSQL
COMMENT ON TABLE app.equipment_requests IS 'Заявки преподавателей на ремонт имеющегося оборудования или закупку нового фонда';
COMMENT ON COLUMN app.equipment_requests.id IS 'Первичный ключ заявки';
COMMENT ON COLUMN app.equipment_requests.request_type IS 'Тип заявки: repair (ремонт) или new (новое оборудование)';
COMMENT ON COLUMN app.equipment_requests.equipment_id IS 'Ссылка на неисправное оборудование (FK на app.equipments, NULL для new)';
COMMENT ON COLUMN app.equipment_requests.requested_item_name IS 'Наименование оборудования при заявке на закупку нового';
COMMENT ON COLUMN app.equipment_requests.user_id IS 'UUID автора заявки (FK на app.users)';
COMMENT ON COLUMN app.equipment_requests.description IS 'Подробное описание дефекта или обоснование закупки';
COMMENT ON COLUMN app.equipment_requests.status IS 'Статус: pending (на рассмотрении), approved (одобрено), in_progress (в ремонте/закупке), completed (выполнено), rejected (отклонено)';
COMMENT ON COLUMN app.equipment_requests.admin_comment IS 'Комментарий лаборанта/администратора';
COMMENT ON COLUMN app.equipment_requests.resolved_by IS 'UUID администратора, закрывшего заявку';

-- Индексы для фильтрации и очередей обработки
CREATE INDEX IF NOT EXISTS idx_requests_status ON app.equipment_requests (status);
CREATE INDEX IF NOT EXISTS idx_requests_type ON app.equipment_requests (request_type);
CREATE INDEX IF NOT EXISTS idx_requests_user ON app.equipment_requests (user_id);
CREATE INDEX IF NOT EXISTS idx_requests_equipment ON app.equipment_requests (equipment_id);
