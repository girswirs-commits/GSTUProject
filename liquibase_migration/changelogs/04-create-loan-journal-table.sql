--liquibase formatted sql
--changeset system:04-create-loan-journal-table
--comment: Создание журнала броней и выдач app.loan_journal

CREATE TABLE IF NOT EXISTS app.loan_journal (
    id BIGSERIAL PRIMARY KEY,
    
    -- Ссылка на штучное оборудование (NULL если выдана методичка)
    equipment_id BIGINT REFERENCES app.equipments(id) ON DELETE RESTRICT,
    
    -- Ссылка на партию методичек (NULL если выдано оборудование)
    inventory_batch_id BIGINT REFERENCES app.inventory_batches(id) ON DELETE RESTRICT,
    
    -- Внешний ключ на пользователя по его UUID
    user_id UUID NOT NULL REFERENCES app.users(id) ON DELETE RESTRICT,
    
    -- Количество экземпляров (для методичек/партий)
    quantity INT NOT NULL DEFAULT 1 CHECK (quantity >= 1),
    
    -- Дата и время начала брони / выдачи (Issues at)
    start_time TIMESTAMPTZ NOT NULL,
    
    -- Срок возврата (Due time / Вернуть до)
    due_time TIMESTAMPTZ NOT NULL,
    
    -- Дата и время фактической выдачи лаборантом
    actual_issued_at TIMESTAMPTZ,
    
    -- Дата и время фактического возврата оборудования
    returned_at TIMESTAMPTZ,
    
    -- Статус брони / выдачи
    status VARCHAR(20) NOT NULL DEFAULT 'reserved' CHECK (status IN ('reserved', 'issued', 'returned', 'overdue', 'cancelled')),
    
    -- Фиксация состояния оборудования при выдаче и возврате
    condition_on_issue VARCHAR(20) CHECK (condition_on_issue IN ('ok', 'damaged_case', 'broken', 'lost')),
    condition_on_return VARCHAR(20) CHECK (condition_on_return IN ('ok', 'damaged_case', 'broken', 'lost')),
    
    -- Дата создания заявки
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    
    -- Ограничение: срок сдачи строго позже начала бронирования
    CONSTRAINT check_loan_dates CHECK (due_time > start_time),
    
    -- Ограничение: в записи должно быть заполнено ровно одно поле (либо equipment, либо inventory_batch)
    CONSTRAINT check_loan_item_xor CHECK (
        (equipment_id IS NOT NULL AND inventory_batch_id IS NULL) OR
        (equipment_id IS NULL AND inventory_batch_id IS NOT NULL)
    )
);

COMMENT ON TABLE app.loan_journal IS 'Журнал бронирования и фактических выдач оборудования и методичек';
COMMENT ON COLUMN app.loan_journal.id IS 'Первичный ключ записи выдачи';
COMMENT ON COLUMN app.loan_journal.equipment_id IS 'Ссылка на штучное оборудование (NULL если бронируется методичка)';
COMMENT ON COLUMN app.loan_journal.inventory_batch_id IS 'Ссылка на партию методичек (NULL если бронируется штучное оборудование)';
COMMENT ON COLUMN app.loan_journal.user_id IS 'UUID пользователя, оформившего бронь (FK на app.users.id)';
COMMENT ON COLUMN app.loan_journal.quantity IS 'Количество запрашиваемых единиц (для методичек)';
COMMENT ON COLUMN app.loan_journal.start_time IS 'Дата и время начала периода бронирования';
COMMENT ON COLUMN app.loan_journal.due_time IS 'Планируемый срок сдачи оборудования';
COMMENT ON COLUMN app.loan_journal.actual_issued_at IS 'Фактическое время выдачи лаборантом в руки';
COMMENT ON COLUMN app.loan_journal.returned_at IS 'Фактическое время возврата оборудования на кафедру';
COMMENT ON COLUMN app.loan_journal.status IS 'Статус: reserved (забронировано), issued (выдано), returned (возвращено), overdue (просрочено), cancelled (отменено)';
