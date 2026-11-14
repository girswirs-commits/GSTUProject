# GSTUProject - учёт и бронирование оборудования

Одно серверное Django-приложение: каталог, брони, заявки, Django admin и CSV.
Шаблоны и статика находятся в Front. Вход по email через Keycloak,
локальный пользователь связан с ним по уникальному UUID из проверенного sub.

## Содержание

- [Запуск на Windows и Linux](#запуск)
- [Полная пошаговая инструкция](docs/local-setup.md)
- [Адреса и первый вход](#адреса-и-первый-вход)
- [Роли и возможности](#роли-и-возможности)
- [Импорт CSV](#импорт-csv)
- [Компоненты и данные](#компоненты-и-данные)
- [Переменные окружения](#переменные-окружения)
- [Проверки](docs/checks.md)
- [Перенос существующего стенда](docs/migration.md)

## Запуск

Нужны Docker Engine с Compose v2.20+ и Python 3.10+ для вспомогательных скриптов.
В контейнере приложения используется Python 3.12. На Windows запустите Docker
Desktop с WSL 2 и Linux containers. Все команды выполняются из корня GSTUProject.

Windows PowerShell:

```powershell
py -3 scripts/init_env.py
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300
docker compose ps --all
```

Linux:

```bash
python3 scripts/init_env.py
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300
docker compose ps --all
```

Ожидается: db, keycloak и web healthy; worker и scheduler работают;
setup завершился с кодом 0. Первая сборка скачивает образы и зависимости.
Генератор создаёт .env со случайными секретами. При существующем файле сообщает
о пропуске и завершается успешно (код 0), сохранив настройки и секреты без изменений.
На Linux файл получает права 0600; на Windows доступ определяется ACL каталога.
Полный `docker compose config` выводит секреты, поэтому используется --quiet.

Если порты заняты, создайте отдельное окружение до первого запуска:

```text
python3 scripts/init_env.py --output .env.demo --web-port 8001 --keycloak-port 8081 --project-name gstu-demo-2
docker compose --env-file .env.demo up -d --build --wait --wait-timeout 300
```

На Windows замените python3 на py -3. Во всех следующих командах этого стенда
также указывайте --env-file .env.demo. APP_ORIGIN и KEYCLOAK_SERVER_URL должны
содержать localhost с теми же портами. Для входа используйте localhost,
чтобы callback точно совпал с настройкой клиента.

## Адреса и первый вход

| Раздел | Адрес по умолчанию |
| --- | --- |
| Каталог | http://localhost:8000/equipment/ |
| Вход | http://localhost:8000/accounts/login/ |
| Мои брони | http://localhost:8000/bookings/my/ |
| Управление выдачей | http://localhost:8000/bookings/manage/ |
| CSV | http://localhost:8000/csv-import/upload/ |
| Django admin | http://localhost:8000/admin/ |
| Keycloak admin | http://localhost:8080/admin/ |
| Проверка web и БД | http://localhost:8000/health/ |

Откройте .env локально: APP_ADMIN_EMAIL - логин администратора приложения,
APP_ADMIN_PASSWORD - его первый временный пароль. При первом входе Keycloak
попросит установить новый пароль. Начальный пароль из .env после этого не подходит.
setup сверяет UUID и роль admin через служебный API, сохраняя локальную привязку.
Повторный запуск сохраняет UUID и не сбрасывает пароль.

KC_BOOTSTRAP_ADMIN_USERNAME и KC_BOOTSTRAP_ADMIN_PASSWORD относятся к отдельной
технической учётке консоли Keycloak в master. Для управления пользователями
выберите realm gstu. Роль admin приложения сама по себе не даёт прав в master.

Django admin использует тот же SSO. Пароли пользователей вводятся в Keycloak,
локальный password-вход отключён. Выход завершает сессии Django и Keycloak.
Полномочия открытой сессии подтверждаются через OIDC каждые 5 минут или раньше,
если истёк ID token. При запросе POST с истёкшим подтверждением обновите страницу
и повторите действие.

## Роли и возможности

Сохраняются две роли исходного приложения:

| Роль | Возможности |
| --- | --- |
| user | Каталог, свои брони и отмена, заявки, личный кабинет. До 3 календарных дней и не более 2 активных/выданных броней. |
| admin | Все брони, выдача/возврат/отмена, каталог, рассмотрение заявок и блокировки. До 14 календарных дней. |

admin получает is_staff и ограниченную группу Django permissions, без superuser.
Через эту группу нельзя менять UUID, роли, пароли и права других пользователей.
При следующем подтверждённом входе отзыв admin снимает staff и permissions.
Специальных email с административными правами нет.

В FT_NFT_trebovaniya.md указаны рабочие дни студента и отдельный срок преподавателя,
а раздел ролей и README исходного проекта описывают user/admin. Изменение этих
бизнес-правил требует отдельного согласования; роль teacher не добавлена.

## Импорт CSV

Администратор загружает файл через страницу CSV. Формат есть в users_sample.csv:

```csv
email,first_name,last_name,role,group_name
ivan@example.test,Иван,Иванов,user,ИТ-31
petr@example.test,Пётр,Петров,user,Кафедра ИТ
```

Обязательны первые четыре колонки; group_name можно опустить. UTF-8/BOM или
cp1251, разделитель запятая или точка с запятой. До 1000 записей и 5 МБ.
Email нормализуется, дубликаты и неполные строки отклоняются до сохранения.
Пароли в CSV не принимаются. Для admin используется отдельная настройка роли
в Keycloak и явная [команда привязки](docs/checks.md#служебный-клиент-и-явная-привязка).

Импорт сохраняет пользователей и задания в одной транзакции. Worker создаёт
аккаунты через gstu-provisioner. Страница показывает pending/synced/failed,
попытки и последнюю ошибку. При недоступности Keycloak задания остаются в БД.
Разовый проход и ручной повтор после исправления ошибки:

```text
docker compose exec worker python manage.py process_sync_jobs --once
docker compose exec worker python manage.py process_sync_jobs --once --retry-failed
```

Известный UUID используется повторно. Если после сбоя создания email уже занят,
оператор сверяет UUID и роль в Keycloak и явно связывает профиль командой
bind_keycloak_user. Автоматического присвоения аккаунта по одному email нет.

Когда статус synced, оператор выдаёт первый пароль:

```text
docker compose exec worker python manage.py set_initial_password --email person@example.test
```

Команда один раз показывает случайный временный пароль. Передайте его пользователю
защищённым способом. Keycloak потребует смену при первом входе. Пароль не хранится
в Django, outbox или отчёте. Повтор CSV сохраняет UUID, историю и действующий пароль.
Повторная выдача допускается явным флагом --reset.

## Компоненты и данные

| Компонент | Назначение |
| --- | --- |
| db | PostgreSQL 17.11, одна БД gstu, постоянный volume demo_data_v2 |
| keycloak | Оптимизированный Keycloak 26.8.1 с realm gstu |
| setup | Один запуск миграций, демонстрационного каталога и привязки admin |
| web | Django 6.1.3, Gunicorn с 2 workers, WhiteNoise для статики |
| worker | Очередь синхронизации CSV, тот же код и образ Django |
| scheduler | Две ночные задачи, явный отдельный процесс того же Django |

Django подключается ролью gstu_app к схеме app, Keycloak - gstu_keycloak к схеме
keycloak. Чтение чужой схемы запрещено. btree_gist заранее устанавливает postgres;
роль приложения не имеет SUPERUSER/CREATEDB/CREATEROLE. БД наружу не публикуется.
Web и Keycloak публикуют порты только на 127.0.0.1. Отдельного frontend-контейнера
для серверных шаблонов нет.

Остановка и повторный запуск с сохранением данных:

```text
docker compose down
docker compose up -d --wait --wait-timeout 300
```

Не используйте down --volumes для обычной остановки: эта команда удаляет данные.
Новый том demo_data_v2 отделён от старого postgres_data. Существующие данные
автоматически не переносятся, порядок перехода описан в docs/migration.md.

Диагностика:

```text
docker compose logs --tail=100 setup web
docker compose logs --tail=100 keycloak worker scheduler
docker compose exec web python manage.py check
```

## Переменные окружения

| Переменная | Назначение |
| --- | --- |
| COMPOSE_PROJECT_NAME | Имя отдельного стенда и его volume |
| WEB_PORT, KEYCLOAK_PORT | Опубликованные localhost-порты |
| APP_ORIGIN, KEYCLOAK_SERVER_URL | Внешние адреса Django и issuer Keycloak |
| SECRET_KEY | Подпись Django session |
| POSTGRES_ADMIN_PASSWORD | Обслуживание PostgreSQL; приложению не передаётся |
| APP_DB_PASSWORD, KEYCLOAK_DB_PASSWORD | Независимые пароли ролей БД |
| OIDC_RP_CLIENT_SECRET | Конфиденциальный browser client gstu-app |
| KEYCLOAK_SERVICE_CLIENT_SECRET | gstu-provisioner, только client_credentials |
| APP_ADMIN_EMAIL, APP_ADMIN_PASSWORD | Начальный admin приложения и временный пароль |
| KC_BOOTSTRAP_ADMIN_USERNAME, KC_BOOTSTRAP_ADMIN_PASSWORD | Отдельный начальный admin Keycloak |
| LOAD_DEMO_DATA | true создаёт пример каталога; false для переноса своего каталога |
| DEBUG, ALLOWED_HOSTS | По умолчанию false и localhost,127.0.0.1 |

Compose задаёт внутренние адреса db:5432 и keycloak:8080. Проверяемый issuer
остаётся внешним KEYCLOAK_SERVER_URL/realms/gstu. TLS verify включён, timeout 10 с.
Секреты передаются при запуске и не входят в образы. Изменение .env не меняет
пароли существующих PostgreSQL-ролей или уже импортированного realm.

## Сквозная проверка на новом стенде

Создайте отдельный project и свободные порты. Скрипт создаёт тестовые аккаунты
и брони, проверяет отказ Keycloak и останавливает/поднимает только этот project.

Linux:

```bash
python3 scripts/init_env.py --output .env.check --web-port 18010 --keycloak-port 18090 --project-name gstu-demo-verify-local
docker compose --env-file .env.check up -d --build --wait --wait-timeout 300
python3 scripts/smoke_demo.py --env-file .env.check --restart
```

Windows PowerShell:

```powershell
py -3 scripts/init_env.py --output .env.check --web-port 18010 --keycloak-port 18090 --project-name gstu-demo-verify-local
docker compose --env-file .env.check up -d --build --wait --wait-timeout 300
py -3 scripts/smoke_demo.py --env-file .env.check --restart
```

Ожидаются строки OK для всех этапов и `complete demonstration passed`.
При повторе на том же тестовом project после смены первого пароля используйте
--reset-demo-admin. Он работает только для имён gstu-demo-verify-* и сбрасывает
пароль только начального тестового admin. Для обычного стенда этот флаг не нужен.
Подробности модульных проверок и проверенного окружения - в docs/checks.md.
