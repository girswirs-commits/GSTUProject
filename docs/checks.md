# Проверки приложения и стенда

## Модульные проверки на PostgreSQL

Создайте отдельный файл с `CHECK_DB_PASSWORD`, `CHECK_SECRET_KEY` и уникальным
`CHECK_IMAGE` (например, `gstu-check-local:latest`). Значения паролей и секретов
генерируются случайно и не добавляются в Git. Файл содержит обычные строки KEY=VALUE.

```text
docker compose --env-file .env.tests -p gstu-check-local -f compose.check.yaml run --build --rm checks
docker compose --env-file .env.tests -p gstu-check-local -f compose.check.yaml down
```

`run` ждёт успешного завершения Liquibase и возвращает код завершения tests.
`--abort-on-container-exit` здесь не подходит: Liquibase завершается раньше checks,
поэтому Compose может остановить тесты до результата. После проверки `down`
останавливает изолированную тестовую БД, сохраняя её том.
Создаются отдельные project/volume. Выполняются Liquibase clean/repeat, pip check,
Django check, проверка отсутствия незаписанных изменений моделей, служебные migrations
и тесты. Миграции unmanaged-моделей сохраняют только состояние Django, без создания
бизнес-таблиц. Бизнес-таблицы unmanaged создаются в
тестовой PostgreSQL тем же упорядоченным SQL через LiquibaseSchemaRunner.
Тестовая роль может создавать отдельную test_* базу; production gstu_app такого права не имеет.

Покрытие включает:

- UUID-привязку и отказ автоматического присвоения аккаунта по email;
- подпись, issuer/audience/nonce/срок JWT, сессии, отзыв ролей и CSRF;
- CSV, повторный импорт, durable очередь и ручные конфликты;
- бронирование, выдачу/возврат, отмену после блокировки и журнал событий;
- конкурентный лимит пользователя, единственную физическую выдачу и остатки партий;
- заявки, локальные даты, сохранение истории и разграничение доступа;
- метаданные медиа, валидацию файлов, ошибки хранилища и права.

`--keepdb` допускается только при совпадении fingerprint SQL-схемы. После изменения
SQL тестовую базу нужно пересоздать. Автоматическое удаление или изменение боевой БД
тестовый runner не выполняет.

## Полный HTTP-сценарий

Запускается только в отдельном project `gstu-demo-verify-*`:

```text
python3 scripts/init_env.py --output .env.check --web-port 18040 --keycloak-port 18120 --project-name gstu-demo-verify-local
docker compose --env-file .env.check up -d --build --wait --wait-timeout 300
python3 scripts/smoke_demo.py --env-file .env.check --restart
```

На Windows используется `py -3`. Скрипт проверяет реальные PostgreSQL, Keycloak,
Django API, nginx и S3. Создаёт пользователей и брони, выполняет вход со сменой
временного пароля, импорт, выдачу/возврат, ограничения, журнал, загрузку фото/PDF,
изменение email, отзыв admin, отказ Keycloak и восстановление worker.
С `--restart` выполняется down/up без удаления томов и сверяется сохранность данных/файлов.
Пароли и токены в вывод не включаются. Ожидается `complete demonstration passed`.

Повторный прогон меняет тестовые данные. Для воспроизводимой проверки лучше
новое окружение; сброс первого пароля admin допускается флагом `--reset-demo-admin`
только в изолированном тестовом project.

## Проверки клиента

```text
node --test front/PROJEKT_FRONT_ani_final/tests/api.test.mjs
```

Дополнительный сценарий поведения интерфейса описан в
[front/PROJEKT_FRONT_ani_final/tests/README.md](../front/PROJEKT_FRONT_ani_final/tests/README.md).
Он использует управляемые ответы API и дополняет реальную проверку общего стенда.
При приёмке общего стенда нужно также открыть настоящий интерфейс и выполнить
действия под user/admin, проверить сообщения об ошибках, журналы, файлы и мобильную ширину.

## Явная привязка учётной записи

После ручной сверки UUID, email, активности и роли в Keycloak:

```text
docker compose exec web python manage.py bind_keycloak_user --email ivan@example.test --sub UUID_ИЗ_KEYCLOAK
docker compose exec web python manage.py bind_keycloak_user --email ivan@example.test --sub UUID_ИЗ_KEYCLOAK --apply
```

Без `--apply` команда показывает план. Существующую связь с другим UUID не заменяет.
Начальный admin подготавливается setup через `bootstrap_admin --apply`.
