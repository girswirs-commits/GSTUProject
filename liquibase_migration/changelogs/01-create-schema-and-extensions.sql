--liquibase formatted sql
--changeset system:01-create-schema-and-extensions
--comment: Создание рабочей схемы app и необходимых расширений PostgreSQL

-- Создание схемы app согласно требованиям проекта
CREATE SCHEMA IF NOT EXISTS app;

-- Расширение для генерации UUID версии 4
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Расширение btree_gist необходимо для составных GiST-индексов и ExclusionConstraint
CREATE EXTENSION IF NOT EXISTS "btree_gist";
