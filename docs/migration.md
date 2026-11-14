# Перенос существующего стенда

Новый Compose рассчитан на чистую установку с одной БД gstu и схемами app/keycloak.
Исходный Compose использовал gstu_db и keycloak_db в общем postgres_data.
Новый volume называется demo_data_v2: старые данные не используются и не удаляются.

Смена файла Compose сама по себе не переносит данные. Не удаляйте postgres_data
и не запускайте PostgreSQL 17 поверх каталога PostgreSQL 16. Перенос сначала
выполняется на отдельных копиях; переключение допустимо после проверки пользователей,
UUID, каталога и броней. Старый стенд и резервные копии сохраняются до приёмки.

## 1. Сохранить исходное состояние

В каталоге старого стенда создайте backups. Linux: mkdir -p backups;
Windows PowerShell: New-Item -ItemType Directory -Force backups.
Сохраните старый .env локально и запишите версии образов и commit исходного кода.
Не добавляйте эти файлы в Git. backups и окружения исключены из репозитория.

Для исходных имён БД и контейнера из прежнего Compose:

```text
docker compose exec -T db pg_dump -U postgres -Fc -d gstu_db -f /tmp/gstu-app.dump
docker compose exec -T db pg_dump -U postgres -Fc -d keycloak_db -f /tmp/gstu-keycloak.dump
docker cp gstu_postgres:/tmp/gstu-app.dump ./backups/gstu-app.dump
docker cp gstu_postgres:/tmp/gstu-keycloak.dump ./backups/gstu-keycloak.dump
```

Бинарный dump создаётся в контейнере и копируется через docker cp. Это не зависит
от кодировки перенаправления PowerShell. Копия Keycloak содержит credentials,
поэтому ограничьте доступ к backups. Проверьте pg_restore --list для обоих файлов
и восстановление на отдельных тестовых БД той же версии.

## 2. Подготовить копию Django

На восстановленной копии старой gstu_db используйте новый web-образ с отдельным
env-файлом подключения к этой копии. Перед миграциями выполните:

```text
python manage.py audit_keycloak_ids
python manage.py migrate --noinput
```

Это команды внутри нового образа, подключённого только к копии старой БД.
Не подменяйте .env работающего стенда. Миграция 0002 нормализует пустые строки
в NULL и валидные UUID. Невалидные UUID и дубликаты останавливают транзакцию;
исправляйте их после сверки с Keycloak. Перепривязки по совпадению email нет.

Миграция 0003 делает прежние локальные пароли unusable, снимает старые staff и
superuser. Прежние Django-сессии завершаются. Пароли в Keycloak не меняются;
после следующего OIDC-входа права назначаются заново по проверенной роли.
User.id, профили, оборудование и брони сохраняются. Пользователь без UUID
потребует явной команды привязки из docs/checks.md.

Для переносимого экспорта данных Django после миграций можно использовать:

```text
python manage.py dumpdata auth.group accounts equipment bookings --natural-foreign --indent 2 --output /tmp/app-data.json
```

Вывод сохраняется в файл контейнера, затем копируется через docker cp.
Не включайте sessions и django_apscheduler: сессии закрываются, расписание
создаёт отдельный процесс. Contenttypes и permissions создаются миграциями;
--natural-foreign сохраняет ссылки на группы и permissions по естественным ключам.
Сигналы профиля учитывают raw-загрузку fixture. Roundtrip User/Profile с
сохранением PK и UUID проверен тестом.

## 3. Подготовить Keycloak без смены UUID

Предпочтительно переносить серверную БД на копиях либо выполнить полный offline
export/import realm с пользователями и credentials. Не создавайте всех пользователей
заново через CSV: это изменит sub и потеряет связь с историей Django.

Для offline export остановите все экземпляры Keycloak, работающие с экспортируемой
копией БД. Используйте kc.sh export той же версии, что у исходного сервера,
с --realm gstu --users realm_file. Сохраните export закрытым от посторонних.
Сравните ID пользователей с UserProfile.keycloak_id до импорта в новый realm.

Сохраните realm gstu, UUID пользователей и роли user/admin. Клиент gstu-app
должен получить Code + PKCE S256, scope basic/profile/email/roles, mapper ролей
в ID token, точные APP_ORIGIN/oidc/callback/ и APP_ORIGIN/ для logout.
Старый master-доступ Django заменяется отдельным gstu-provisioner с правами
manage-users/query-users/view-realm. Добавьте group_name в User Profile и mapper
по образцу keycloak/gstu-realm.jsonc. Назначьте первому admin настоящую роль admin;
специальный email больше не даёт прав.

Импорт при старте не обновляет уже существующий realm. Изменения clients и User
Profile в действующем realm применяются явно через консоль/Admin API администратора.
Секреты новых clients должны совпасть с новым env-файлом. Обычный служебный клиент
сам не имеет прав переустраивать realm.

## 4. Собрать одну БД на новом volume

Поднимите только db нового project: init создаст gstu, две роли, две пустые схемы
и btree_gist в public. Роль gstu_app имеет USAGE public для операторов расширения,
но не CREATE; Keycloak не получает доступа к схеме приложения.

Есть два пути переноса Django:

- Применить миграции новой БД и загрузить подготовленную fixture до bootstrap admin
  и демонстрационного каталога. Для существующего каталога задайте LOAD_DEMO_DATA=false.
- На промежуточной копии перенести старую public в app, затем восстановить только
  эту схему на новом volume, сохранив владельца gstu_app. btree_gist должен остаться
  в public, как в init-скрипте. Проверка ExclusionConstraint обязательна.

Keycloak переносится в keycloak тем же способом через промежуточную схему либо
импортом полного realm в пустой сервер. pg_restore --schema выбирает схему,
а не переименовывает её. Не заменяйте public на app/keycloak текстовым поиском
по SQL dump. Изменение владельцев и перенос расширения выполняйте на копии,
не выдавая приложению постоянные SUPERUSER/CREATEDB/CREATEROLE.

Порядок целевого запуска: db -> восстановление схем/данных и realm -> миграции
Django -> явный bootstrap admin -> web/worker/scheduler. На промежуточных шагах
используйте compose run --no-deps, чтобы setup не успел создать другого локального
пользователя до загрузки старых User.id. Не выполняйте loaddata поверх уже
наполненного демонстрационного каталога.

## 5. Проверить и переключить

До переключения сравните количество и ID пользователей, профилей, оборудования
и броней, а также каждый заполненный keycloak_id. Проверьте роли БД без superuser,
search_path и запрет чтения чужой схемы. Выполните check и
makemigrations --check --dry-run, создайте пересекающиеся тестовые брони.

Проверьте вход существующего admin и обычного пользователя, их прежнюю историю,
импорт нового пользователя, выдачу временного пароля, logout и перезапуск.
Операторские команды - в docs/checks.md. После проверки переключите адреса и порты;
исходный volume оставьте для отката. Удаление старых данных в этом проекте не
автоматизировано. Полный перенос конкретной старой установки требует проверки
её резервных копий; в этой работе проверены чистая установка и безопасные миграции
на подготовленных тестовых данных.
