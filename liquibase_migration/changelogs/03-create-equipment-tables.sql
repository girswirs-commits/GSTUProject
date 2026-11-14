--liquibase formatted sql
--changeset system:03-create-equipment-tables
--comment: Создание таблиц категорий, штучного оборудования и партий методичек

-- 1. Таблица категорий фонда
CREATE TABLE IF NOT EXISTS app.categories (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE app.categories IS 'Категории оборудования и методических материалов кафедры';
COMMENT ON COLUMN app.categories.id IS 'Первичный ключ категории';
COMMENT ON COLUMN app.categories.name IS 'Уникальное название категории (проекторы, паяльные станции и т.д.)';


-- 2. Таблица штучного оборудования с инвентарными номерами (equipments)
CREATE TABLE IF NOT EXISTS app.equipments (
    id BIGSERIAL PRIMARY KEY,
    category_id BIGINT NOT NULL REFERENCES app.categories(id) ON DELETE RESTRICT,
    name VARCHAR(255) NOT NULL,
    serial_num VARCHAR(255) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'available' CHECK (status IN ('available', 'reserved', 'issued', 'repair', 'blacklist')),
    condition VARCHAR(20) NOT NULL DEFAULT 'ok' CHECK (condition IN ('ok', 'damaged_case', 'broken', 'lost')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE app.equipments IS 'Штучные единицы оборудования кафедры с обязательным инвентарным номером';
COMMENT ON COLUMN app.equipments.id IS 'Первичный ключ единицы оборудования';
COMMENT ON COLUMN app.equipments.category_id IS 'Внешний ключ на категорию (app.categories)';
COMMENT ON COLUMN app.equipments.name IS 'Наименование оборудования (например, Плата Arduino Uno)';
COMMENT ON COLUMN app.equipments.serial_num IS 'Уникальный инвентарный номер';
COMMENT ON COLUMN app.equipments.status IS 'Статус: available (свободно), reserved (забронировано), issued (выдано), repair (в ремонте), blacklist (в черном списке)';
COMMENT ON COLUMN app.equipments.condition IS 'Физическое состояние: ok (исправно), damaged_case (поврежден корпус), broken (неисправно), lost (утеряно)';


-- 3. Таблица партий методичек и расходных материалов без инвентарных номеров (inventory_batches)
CREATE TABLE IF NOT EXISTS app.inventory_batches (
    id BIGSERIAL PRIMARY KEY,
    category_id BIGINT NOT NULL REFERENCES app.categories(id) ON DELETE RESTRICT,
    name VARCHAR(255) NOT NULL,
    total_quantity INT NOT NULL DEFAULT 1 CHECK (total_quantity >= 1),
    available_quantity INT NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT check_batch_quantities CHECK (available_quantity >= 0 AND available_quantity <= total_quantity)
);

COMMENT ON TABLE app.inventory_batches IS 'Партии методических пособий и материалов без инвентарных номеров с учётом остатка количества';
COMMENT ON COLUMN app.inventory_batches.id IS 'Первичный ключ партии';
COMMENT ON COLUMN app.inventory_batches.category_id IS 'Внешний ключ на категорию';
COMMENT ON COLUMN app.inventory_batches.name IS 'Название методички или руководства';
COMMENT ON COLUMN app.inventory_batches.total_quantity IS 'Общее число экземпляров в фонде';
COMMENT ON COLUMN app.inventory_batches.available_quantity IS 'Доступный остаток для выдачи';
