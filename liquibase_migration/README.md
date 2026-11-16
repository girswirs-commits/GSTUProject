# Миграции PostgreSQL

Бизнес-таблицы `app` управляются Liquibase, служебные таблицы Django - Django
migrations. История Liquibase всегда находится в `public.databasechangelog` и
`public.databasechangeloglock`. Схема Keycloak изолирована от `app`.

## Запуск

Из корня репозитория:

```bash
python3 scripts/init_env.py
docker compose up -d --build
```

Секреты генерируются в `.env`; существующий файл не перезаписывается.
PostgreSQL и MinIO не публикуют порты на компьютере. Приложение доступно через
frontend nginx на `WEB_PORT`, Keycloak - на `KEYCLOAK_PORT`.
Файл Compose в этом каталоге включает корневой стек и не создаёт второй стенд.

Повторная проверка миграций:

```bash
docker compose run --rm liquibase
docker compose exec -T db psql -U postgres -d gstu -c 'SELECT count(*) FROM public.databasechangelog;'
```

Повторный update не меняет данные и сообщает `Run: 0`. Подключение Liquibase
берётся из корневого Compose, где обе служебные настройки схемы заданы явно как
`public`. Для самостоятельного CLI подключения передайте URL, username и password
через поддерживаемое окружение Liquibase. В properties нет демонстрационных паролей.

Если старая установка уже хранит историю в другой схеме, смена настройки не
переносит эту историю. Не запускайте update с новой настройкой поверх такой БД:
нужен отдельный план переноса. Демостенд проверяется на новом Compose project и volume.

## Changeset

| Файл | Назначение |
| --- | --- |
| 01 | Схема app и расширения UUID/btree_gist |
| 02 | Пользователи с UUID, ролью user/admin и блокировкой |
| 03 | Категории, физические приборы и количественные партии |
| 04 | Бронирования и фактические выдачи |
| 05 | Защита от пересечения интервалов и индексы |
| 06 | Заявки на ремонт и закупку |
| 07 | Основное фото, галерея, PDF и поля аватара |
| 08 | Одна незавершённая физическая выдача, quantity=1 и audit_events |
| 09 | Имя/фамилия пользователя и сохранение исполнителя заявки |

`08` останавливается на конфликтующих старых данных, не исправляя их молча.
`audit_events` сохраняет исполнителя, прежний/новый статус, время и JSON-детали.
Ссылки на пользователя, бронь и заявку защищены от удаления через RESTRICT.
Прикладной код записывает события в одной транзакции с бизнес-операцией.

## Медиа

`equipment_media` отображает таблицы SQL 07 unmanaged-моделями. Бинарные файлы
хранятся в приватном S3-бакете; в PostgreSQL сохраняются ключи и метаданные.
При каждом чтении API формирует свежие подписанные ссылки сроком на один час.
Сохранённые URL не используются как источник ссылки.

Внутренний `S3_ENDPOINT_URL` по умолчанию `http://minio:9000`.
`S3_PUBLIC_ENDPOINT_URL` по умолчанию совпадает с `APP_ORIGIN`: nginx проксирует
`/<S3_BUCKET>/` без изменения пути и Host, разрешая только GET/HEAD.
Загрузка проходит через Django с проверкой роли admin, CSRF, размера и формата.

Параметры внешнего S3: `S3_ENDPOINT_URL`, `S3_PUBLIC_ENDPOINT_URL`, `S3_BUCKET`,
`S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_REGION`. Бакет создаётся командой
`init_media_bucket`, которая сохраняет существующие объекты при повторном запуске.

Проверка реальных операций и сохранения после перезапуска в тестовом project:

```bash
docker compose exec web python manage.py check_media_storage --connect-origin http://frontend --keep
docker compose restart minio
docker compose exec web python manage.py check_media_storage --connect-origin http://frontend --existing
```

Команда использует только `checks/storage-persistence.txt`, проверяет приватность,
подписанный HTTP GET и удаление. Для внешнего S3 опустите `--connect-origin`.
При резервном копировании сохраняйте и PostgreSQL, и объекты S3: одних метаданных
недостаточно. Не удаляйте volumes при обычном перезапуске.

## PostgreSQL tests

`compose.check.yaml` выполняет clean/repeat Liquibase в отдельном project.
`CHECK_DB_PASSWORD`, `CHECK_SECRET_KEY` и уникальный `CHECK_IMAGE` задаются в
отдельном env-файле. Для unmanaged-моделей используется
`equipment_media.test_runner.LiquibaseSchemaRunner`: он создаёт SQL-схему из master
changelog в новой БД `test_*` до Django migrations. Test DB роль должна иметь CREATEDB.
Рабочая роль приложения остаётся NOCREATEDB.

Runner включает unmanaged-таблицы в очистку TransactionTestCase. `--keepdb` допускается
только при совпадении fingerprint SQL; после изменения схемы пересоздайте test DB.
Для независимых media/SQL проверок до подключения API URLConf используйте
`python manage.py test infra_tests --settings=infra_tests.settings --noinput`.
