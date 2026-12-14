# Развёртывание полного локального стенда

## Если вы уже запускали старую версию

Для демонстрации рекомендуется новая чистая установка. Старые тестовые данные
переносить не нужно. Простого `git pull` или замены файлов недостаточно:
локальные `.env`/`.env.*` и Docker volumes сохраняются после обновления исходников.
Генератор не дополняет существующий env-файл новыми параметрами.

1. Оставьте прежнюю папку отдельно, например `GSTUProject-old`.
   Распакуйте актуальный ZIP в новую пустую папку или заново клонируйте `main`:

   ```text
   git clone git@github.com:girswirs-commits/GSTUProject.git GSTUProject-current
   cd GSTUProject-current
   ```

2. Не копируйте старые `.env`/`.env.*` в новую папку. Создайте в ней новый `.env`
   с отдельным именем Compose project и портами, отличными от старого стенда.

   Windows PowerShell:

   ```powershell
   py -3 scripts/init_env.py --project-name gstu-demo-current --web-port 8001 --keycloak-port 8081
   ```

   Linux:

   ```bash
   python3 scripts/init_env.py --project-name gstu-demo-current --web-port 8001 --keycloak-port 8081
   ```

3. Выполните команды запуска из шага 3 ниже. Приложение откроется на
   http://localhost:8001/, Keycloak - на http://localhost:8081/.
   Реквизиты первого входа берите из **нового** `.env`; прежний пароль к новой
   установке не относится.

Имя project определяет отдельные контейнеры и тома БД/S3. Если
`gstu-demo-current` уже использовался, выберите новое имя, например
`gstu-demo-current-2`. Если порты 8001/8081 заняты, укажите другие свободные порты
при генерации. Старые Docker volumes не подключаются к новому project.

Если генератор сообщил, что `.env` уже существует, проверьте текущую папку:
для этого сценария нужна новая пустая копия проекта без прежнего env-файла.
Все команды Compose выполняйте из новой папки; обычный `docker compose` использует
её `.env`. Удалять старые volumes командой `down -v` для такого перехода не требуется.

Если вместо демонстрационных записей нужно перенести реальные данные, используйте
отдельный порядок из [migration.md](migration.md). После подготовки нового `.env`
переходите сразу к шагу 3.

## 1. Подготовить компьютер и исходники

Нужны Docker с Compose v2.20+ и Python 3.10+. На Windows используйте Docker Desktop,
WSL 2 и Linux containers; на Linux запущенный Docker Engine. Проверьте:

```text
docker version
docker compose version
```

`docker version` должен показывать Server. Распакуйте ZIP в отдельную папку или
клонируйте репозиторий. Откройте PowerShell/терминал в корне проекта, где находятся
`docker-compose.yml`, `Back`, `front` и `liquibase_migration`. При распаковке ZIP
может потребоваться перейти на один уровень глубже, в папку `GSTUProject`.

## 2. Создать настройки

Windows PowerShell:

```powershell
py -3 scripts/init_env.py
```

Linux:

```bash
python3 scripts/init_env.py
```

Появится `.env` со случайными секретами БД, Keycloak и S3. Если файл существует,
генератор сообщит о пропуске и завершится успешно, сохранив его без изменений.
Секреты не выводятся. Не добавляйте `.env` в Git.
Если `.env` остался от старой версии без параметров S3, он автоматически не
дополняется. Для новой чистой установки создайте отдельный `.env.demo` и новый
project, как ниже. Перенос существующих данных описан в [migration.md](migration.md).

Перед первым запуском можно изменить `APP_ADMIN_EMAIL`. По умолчанию frontend
работает на 8000, Keycloak на 8080. Для других портов создайте новое окружение:

```text
python3 scripts/init_env.py --output .env.demo --web-port 8001 --keycloak-port 8081 --project-name gstu-demo-2
```

На Windows используйте `py -3`. Далее во всех командах добавляйте
`--env-file .env.demo`, например `docker compose --env-file .env.demo ps --all`.
Изменять настройки действующей базы простым редактированием секретов нельзя.

## 3. Собрать и запустить все компоненты

```text
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300
docker compose ps --all
```

Первая сборка скачивает образы и зависимости. PostgreSQL и Keycloak подготавливают
свои данные, Liquibase создаёт бизнес-схему, storage-init готовит S3-бакет,
setup применяет служебные Django migrations, добавляет демонстрационные приборы
и партии, связывает первого администратора. Эти этапы выполняются автоматически.
Отдельно запускать SQL вручную или поднимать Compose из папки миграций не нужно.

Ожидаемый результат:

- db, keycloak, minio, web и frontend работают и healthy;
- worker и scheduler запущены;
- liquibase, storage-init и setup завершены с кодом 0.

При ошибке смотрите конкретный сервис:

```text
docker compose logs --tail 80 liquibase setup
docker compose logs --tail 80 frontend web
docker compose logs --tail 80 storage-init minio
```

Не публикуйте полный `.env` или вывод `docker compose config`: они содержат секреты.

## 4. Открыть приложение и войти

1. Откройте http://localhost:8000/ - каталог доступен без входа.
2. http://localhost:8000/health/ должен вернуть `{"status":"ok"}`.
3. Нажмите вход через Keycloak или откройте http://localhost:8000/accounts/login/.
4. Введите `APP_ADMIN_EMAIL` и первый `APP_ADMIN_PASSWORD` из своего `.env`.
5. Установите новый пароль по запросу Keycloak. Дальше используйте новый пароль.
6. Откройте http://localhost:8000/admin.html - кабинет администратора приложения.
7. http://localhost:8000/admin/ - отдельная служебная Django admin с тем же SSO.

При других портах используйте адреса из `APP_ORIGIN` и `KEYCLOAK_SERVER_URL`.
Входите через localhost, чтобы адрес callback совпал с настройками клиента.
Техническая Keycloak Console находится на http://localhost:8080/admin/:
для неё используются `KC_BOOTSTRAP_ADMIN_USERNAME/PASSWORD`, затем realm `gstu`.
Это другие реквизиты, не логин администратора приложения.

## 5. Добавить обычного пользователя

1. В кабинете администратора выберите импорт пользователей и загрузите CSV
   формата `users_sample.csv`: email, first_name, last_name, role, group_name.
2. Разрешённая роль импорта - `user`. Пароли в CSV не включаются.
3. Проверьте очередь: после работы worker запись становится синхронизированной.
4. Выдайте индивидуальный временный пароль командой оператора:

   ```text
   docker compose exec web python manage.py set_initial_password --email ivan@example.test
   ```

5. Передайте пароль пользователю. В отдельном браузере/приватном окне он входит
   через Keycloak и устанавливает свой пароль.

Повторный CSV не сбрасывает пароль и не создаёт второй UUID. Повторная выдача
пароля требует `--reset`. Если email уже занят в Keycloak без локальной привязки,
нужна сверка UUID/роли и явная `bind_keycloak_user --apply`, затем повтор задания.

## 6. Проверить рабочие сценарии

- Пользователь бронирует конкретный прибор по инвентарному номеру или количество
  экземпляров партии методичек. Свои записи видит в `profile.html`.
- Администратор выдаёт прибор и принимает возврат, отмечая состояние.
- Выданный прибор отображается занятым и не выдаётся повторно до возврата.
- В кабинете администратора доступны журнал броней и отдельный журнал действий.
- Пользователь создаёт заявку на ремонт/закупку, администратор обрабатывает её.
- Администратор загружает фото/PDF; посетитель каталога открывает файлы по ссылкам.
- Выход завершает Django-сессию и SSO Keycloak.

Все данные берутся из API и PostgreSQL. Статических пользовательских профилей,
выдуманных экземпляров приборов и сообщения об успехе без ответа сервера нет.

## 7. Остановить и запустить повторно

```text
docker compose stop
docker compose up -d --wait --wait-timeout 300
```

После изменения исходников:

```text
docker compose up -d --build --wait --wait-timeout 300
```

Пользователи, брони, история и S3-файлы сохраняются в постоянных томах.
`docker compose down` удаляет контейнеры и сеть, сохраняя тома.
Не используйте `down -v` для обычного перезапуска: он удаляет данные.
Повторные migrations и подготовка бакета не должны очищать существующие записи.

## 8. Изолированная полная проверка

Создайте другой project и порты, чтобы тест не менял ваши демонстрационные записи:

```text
python3 scripts/init_env.py --output .env.check --web-port 18040 --keycloak-port 18120 --project-name gstu-demo-verify-local
docker compose --env-file .env.check up -d --build --wait --wait-timeout 300
python3 scripts/smoke_demo.py --env-file .env.check --restart
```

На Windows замените `python3` на `py -3`. Smoke создаёт тестовых пользователей,
меняет их временные пароли, выполняет реальные запросы и временно останавливает
Keycloak для проверки восстановления очереди. На повторном прогоне используйте
новый чистый project либо добавьте `--reset-demo-admin`; тестовые брони прошлого
неуспешного прогона могут занимать выбранные интервалы.
Подробности модульных проверок находятся в [checks.md](checks.md).

## 9. Частые проблемы

| Проблема | Проверка |
| --- | --- |
| Docker недоступен | Запущен Docker Desktop/daemon, `docker version` показывает Server |
| Порт занят | Создать новое окружение с другими портами |
| Liquibase/setup завершились с ошибкой | Логи сервиса, доступ БД, порядок подготовки и начальная роль admin |
| Liquibase: `password authentication failed for user "postgres"` | `.env` не соответствует уже инициализированному PostgreSQL volume. Не меняйте пароль в `.env` подключённой БД и не удаляйте volume. Для чистого стенда создайте отдельный env и Compose project с новыми портами: `py -3 scripts/init_env.py --output .env.demo-current --web-port 8001 --keycloak-port 8081 --project-name gstu-demo-current` (Windows) или `python3 scripts/init_env.py ...` (Linux), затем `docker compose --env-file .env.demo-current up -d --build --wait --wait-timeout 300`. Старый project и его данные останутся нетронутыми. |
| Invalid redirect_uri | Совпадают localhost, порт APP_ORIGIN и callback `/oidc/callback/` |
| invalid_client после изменения .env | Секреты существующего realm не меняются простым редактированием файла |
| Фото не открывается по старой ссылке | Обновить карточку: подписанная ссылка имеет срок действия |
| S3 недоступен | Логи minio/storage-init, бакет, endpoint и соответствие ключей |
| POST после долгого простоя требует вход | Подтвердить вход и повторить действие; изменения до проверки не выполняются |
| CSV требует ручной сверки | Проверить UUID/роль/email, не перепривязывать аккаунты вслепую |

База и MinIO не публикуют порты на компьютер. Работа с файлами идёт через приложение.
Перенос существующей старой БД описан отдельно в [migration.md](migration.md).
