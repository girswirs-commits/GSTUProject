--liquibase formatted sql
--changeset system:05-constraints-and-indexes
--comment: Добавление ExclusionConstraint (защита от накладок броней) и поисковых индексов

-- 1. Аппаратный запрет PostgreSQL на пересечение интервалов дат активных броней на одну единицу оборудования
ALTER TABLE app.loan_journal
    ADD CONSTRAINT exclude_overlapping_equipment_loans
    EXCLUDE USING gist (
        equipment_id WITH =,
        tstzrange(start_time, due_time, '[)') WITH &&
    )
    WHERE (equipment_id IS NOT NULL AND status IN ('reserved', 'issued', 'overdue'));

-- 2. Индексы для ускорения выборок активных броней по пользователю
CREATE INDEX IF NOT EXISTS idx_loan_user_status
    ON app.loan_journal (user_id, status);

-- 3. Индексы для ускорения поиска броней по оборудованию
CREATE INDEX IF NOT EXISTS idx_loan_equipment_status
    ON app.loan_journal (equipment_id, status);

-- 4. Индексы для поиска броней по партиям методичек
CREATE INDEX IF NOT EXISTS idx_loan_batch_status
    ON app.loan_journal (inventory_batch_id, status);

-- 5. Индекс для фоновой задачи проверки просроченных броней (due_time < NOW())
CREATE INDEX IF NOT EXISTS idx_loan_status_due
    ON app.loan_journal (status, due_time);

-- 6. Индексы для быстрой авторизации и поиска пользователя по email и Keycloak UID
CREATE INDEX IF NOT EXISTS idx_users_email
    ON app.users (email);

CREATE INDEX IF NOT EXISTS idx_users_keycloak_id
    ON app.users (keycloak_id);
