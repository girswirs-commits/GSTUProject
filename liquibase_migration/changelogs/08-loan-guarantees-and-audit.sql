--liquibase formatted sql
--changeset girswirs:08-loan-guarantees-and-audit
--comment: Запрет повторной физической выдачи и сохраняемый журнал действий

-- При конфликтующих существующих данных миграция останавливается без их исправления.
CREATE UNIQUE INDEX one_physical_issue_per_equipment
    ON app.loan_journal (equipment_id)
    WHERE equipment_id IS NOT NULL AND status IN ('issued', 'overdue');
ALTER TABLE app.loan_journal ADD CONSTRAINT equipment_quantity_one
    CHECK (equipment_id IS NULL OR quantity = 1);

CREATE TABLE app.audit_events (
    id BIGSERIAL PRIMARY KEY,
    actor_id UUID REFERENCES app.users(id) ON DELETE RESTRICT,
    loan_id BIGINT REFERENCES app.loan_journal(id) ON DELETE RESTRICT,
    target_user_id UUID REFERENCES app.users(id) ON DELETE RESTRICT,
    request_id BIGINT REFERENCES app.equipment_requests(id) ON DELETE RESTRICT,
    action VARCHAR(40) NOT NULL,
    previous_status VARCHAR(20),
    new_status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    details JSONB NOT NULL DEFAULT '{}'
);
CREATE INDEX audit_events_loan_time ON app.audit_events (loan_id, created_at);
CREATE INDEX audit_events_user_time ON app.audit_events (target_user_id, created_at);
CREATE INDEX audit_events_request_time ON app.audit_events (request_id, created_at);
