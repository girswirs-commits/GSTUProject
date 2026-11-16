#!/usr/bin/env bash
set -euo pipefail
# Только для нового volume. Существующие базы скрипт не изменяет.
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=ON_ERROR_STOP=1 --set=app_password="$APP_DB_PASSWORD" \
  --set=kc_password="$KEYCLOAK_DB_PASSWORD" <<'SQL'
CREATE ROLE gstu_app LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
CREATE ROLE gstu_keycloak LOGIN PASSWORD :'kc_password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
REVOKE ALL ON DATABASE gstu FROM PUBLIC;
GRANT CONNECT ON DATABASE gstu TO gstu_app, gstu_keycloak;
CREATE SCHEMA app AUTHORIZATION gstu_app;
CREATE SCHEMA keycloak AUTHORIZATION gstu_keycloak;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
-- Старую миграцию bookings.0001 не меняем. Расширение устанавливает postgres,
-- роли Django достаточно USAGE public для операторов и функций btree_gist.
CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA public;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA public;
GRANT USAGE ON SCHEMA public TO gstu_app;
ALTER ROLE gstu_app IN DATABASE gstu SET search_path TO app, public;
ALTER ROLE gstu_keycloak IN DATABASE gstu SET search_path TO keycloak;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA app GRANT ALL ON TABLES TO gstu_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA app GRANT ALL ON SEQUENCES TO gstu_app;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA app GRANT ALL ON FUNCTIONS TO gstu_app;
GRANT ALL PRIVILEGES ON SCHEMA app TO gstu_app;
SQL
