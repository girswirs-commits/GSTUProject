--liquibase formatted sql
--changeset girswirs:09-user-names-and-request-history
--comment: Сохранение имени пользователя и исполнителя заявки
ALTER TABLE app.users
    ADD COLUMN first_name VARCHAR(150) NOT NULL DEFAULT '',
    ADD COLUMN last_name VARCHAR(150) NOT NULL DEFAULT '';
ALTER TABLE app.equipment_requests DROP CONSTRAINT equipment_requests_resolved_by_fkey;
ALTER TABLE app.equipment_requests ADD CONSTRAINT equipment_requests_resolved_by_fkey
    FOREIGN KEY (resolved_by) REFERENCES app.users(id) ON DELETE RESTRICT;
