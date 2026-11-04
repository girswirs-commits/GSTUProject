-- Скрипт первоначальной настройки PostgreSQL.
-- Он выполняется ровно один раз при самом первом запуске базы данных в контейнере.
-- Здесь мы создаем изолированные базы для Django и Keycloak,
-- а также включаем расширение btree_gist для защиты от накладок бронирования.

-- 1. Создаем пользователя и базу данных для сервера авторизации Keycloak
CREATE USER keycloak_user WITH PASSWORD 'keycloak_password';
CREATE DATABASE keycloak_db OWNER keycloak_user;
GRANT ALL PRIVILEGES ON DATABASE keycloak_db TO keycloak_user;

-- 2. Создаем отдельного пользователя и базу для нашего сайта Django
CREATE USER gstu_user WITH PASSWORD 'gstu_password';
CREATE DATABASE gstu_db OWNER gstu_user;
GRANT ALL PRIVILEGES ON DATABASE gstu_db TO gstu_user;

-- 3. Переключаемся в базу данных сайта gstu_db
\connect gstu_db

-- Подключаем системное расширение btree_gist:
-- без него PostgreSQL не позволит создать ExclusionConstraint по диапазону дат
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- Даем пользователю сайта полные права на схему public
GRANT ALL ON SCHEMA public TO gstu_user;
