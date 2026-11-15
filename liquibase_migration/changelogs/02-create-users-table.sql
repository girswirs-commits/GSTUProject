--liquibase formatted sql
--changeset system:02-create-users-table
--comment: Создание таблицы пользователей app.users с Primary Key типа UUID

CREATE TABLE IF NOT EXISTS app.users (
    -- UUID в качестве Primary Key согласно обязательному требованию
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Уникальный email пользователя (используется для первичной идентификации при входе)
    email VARCHAR(255) NOT NULL UNIQUE,
    
    -- Идентификатор Keycloak UID (sub) для связывания через OIDC
    keycloak_id VARCHAR(64) UNIQUE,
    
    -- Роль в системе: строго 2 роли (пользователь (преподаватель/студент) и администратор-лаборант)
    role VARCHAR(20) NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    
    -- Кафедра / структурное подразделение / учебная группа
    group_name VARCHAR(50),
    
    -- Статус блокировки пользователя (запрет бронирования при просрочке или порче)
    is_blocked BOOLEAN NOT NULL DEFAULT FALSE,
    
    -- Текстовая причина наложения блокировки
    blocked_reason TEXT,
    
    -- Дата и время блокировки
    blocked_at TIMESTAMPTZ,
    
    -- Временные метки создания и обновления записи
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Описание сущности и её колонок в системном каталоге PostgreSQL
COMMENT ON TABLE app.users IS 'Таблица пользователей кафедры (пользователи: преподаватели/студенты и администраторы-лаборанты)';
COMMENT ON COLUMN app.users.id IS 'Первичный ключ: UUID пользователя (связка с Keycloak sub)';
COMMENT ON COLUMN app.users.email IS 'Электронная почта (первый приоритет проверки при авторизации)';
COMMENT ON COLUMN app.users.keycloak_id IS 'Keycloak UID (второй приоритет проверки при авторизации)';
COMMENT ON COLUMN app.users.role IS 'Роль пользователя: user (пользователь: преподаватель/студент) или admin (администратор)';
COMMENT ON COLUMN app.users.group_name IS 'Кафедра, учебное подразделение или группа';
COMMENT ON COLUMN app.users.is_blocked IS 'Флаг блокировки за нарушения правил бронирования и возврата';
