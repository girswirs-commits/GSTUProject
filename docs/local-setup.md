# Полный локальный стенд

Инструкция для чистого запуска. Если уже есть пользователи и брони старого
стенда, сначала прочитайте [порядок переноса](migration.md).

## 1. Подготовить компьютер и файлы

Нужны Docker с Compose v2.20+ и Python 3.10+. На Windows используйте Docker
Desktop с WSL 2 и Linux containers. Python нужен только для генерации окружения
и smoke-проверки; Django и его зависимости устанавливаются в образ.

Если получен GSTUProject-demo.zip, распакуйте его.

Windows PowerShell:

```powershell
Expand-Archive -LiteralPath .\GSTUProject-demo.zip -DestinationPath .
Set-Location .\GSTUProject
docker version
docker compose version
py -3 --version
```

Linux:

```bash
python3 -m zipfile -e GSTUProject-demo.zip .
cd GSTUProject
docker version
docker compose version
python3 --version
```

При работе через Git вместо ZIP перейдите в уже полученный каталог GSTUProject.
В docker version должны отображаться Client и Server. В корне должны находиться
docker-compose.yml, .env.example, Back, Front, keycloak, init-scripts и scripts.
На Windows при отсутствии py используйте python и проверьте его версию.

## 2. Создать настройки

Windows:

```powershell
py -3 scripts/init_env.py
```

Linux:

```bash
python3 scripts/init_env.py
```

Появится .env с независимыми случайными секретами. Если файл уже существует,
генератор сообщит о пропуске и завершится успешно (код 0), сохранив файл без изменений.
Откройте .env локально в редакторе. При необходимости до первого
запуска измените APP_ADMIN_EMAIL. Секреты и .env не добавляйте в Git.

По умолчанию Django использует порт 8000, Keycloak - 8080. Если они заняты,
создайте другое окружение сразу с нужными портами:

```text
python3 scripts/init_env.py --output .env.demo --web-port 8001 --keycloak-port 8081 --project-name gstu-demo-2
```

На Windows замените python3 на py -3. Далее для такого окружения добавляйте
--env-file .env.demo после docker compose. APP_ORIGIN и KEYCLOAK_SERVER_URL
должны совпадать с портами и не содержать пути или завершающего слеша.

## 3. Собрать и запустить все компоненты

Команды одинаковы для PowerShell и Bash:

```text
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 300
docker compose ps --all
```

Первая сборка скачивает образы и Python-зависимости. Последовательность запуска:

```text
PostgreSQL -> Keycloak -> setup (миграции, каталог, admin) -> web + worker + scheduler
```

Ожидается:

| Сервис | Результат |
| --- | --- |
| db | healthy, одна БД gstu со схемами app и keycloak |
| keycloak | healthy, realm gstu импортирован |
| setup | exited (0), миграции и начальная привязка выполнены |
| web | healthy, Gunicorn принимает запросы |
| worker | работает и обрабатывает задания CSV |
| scheduler | работает, ночные задачи зарегистрированы |

Отдельный контейнер Front не нужен: Django использует Front/templates и статику
внутри того же образа. База наружу не публикуется. Все пользовательские порты
привязаны к 127.0.0.1.

## 4. Проверить сайт и первый вход

1. Откройте http://localhost:8000/health/. Ожидается `{"status": "ok"}`.
2. Откройте http://localhost:8000/equipment/. Без входа доступен каталог из 9 примеров.
3. Откройте http://localhost:8000/accounts/login/ и нажмите вход через Keycloak.
4. Введите APP_ADMIN_EMAIL и APP_ADMIN_PASSWORD из .env.
5. Установите новый пароль по запросу Keycloak. Он заменит временный пароль.
6. Откройте http://localhost:8000/admin/ и http://localhost:8000/csv-import/upload/.
   Оба раздела используют эту же Django session, повторный локальный пароль не нужен.

При других портах используйте адреса из APP_ORIGIN и KEYCLOAK_SERVER_URL.
Открывайте сайт именно через localhost: redirect URI задан точно.

Техническая консоль Keycloak: http://localhost:8080/admin/.
Используйте KC_BOOTSTRAP_ADMIN_USERNAME и KC_BOOTSTRAP_ADMIN_PASSWORD,
затем выберите realm gstu. Это отдельная учётка, не admin приложения.
APP_ADMIN_PASSWORD после смены при входе больше не является действующим паролем.
Перезапуск не возвращает временный пароль.

## 5. Добавить обычного пользователя

1. Под admin откройте страницу CSV и загрузите users_sample.csv или свой файл.
2. Формат: email,first_name,last_name,role,group_name. Роль user, group_name необязателен.
3. Обновите страницу: задание должно перейти из «Ожидает» в «Синхронизирован».
4. В терминале оператора выдайте первый пароль:

   ```text
   docker compose exec worker python manage.py set_initial_password --email ivan@example.test
   ```

5. Команда покажет индивидуальный временный пароль. Передайте его пользователю
   защищённым способом. В отдельном приватном окне войдите с его email, смените пароль.
6. Пользователь может создавать и отменять свои брони. CSV и Django admin ему закрыты.
   Admin выдаёт и принимает оборудование через «Управление бронями».

Обычный импорт не создаёт администраторов. [Явная привязка admin](checks.md#служебный-клиент-и-явная-привязка)
используется отдельно. Повтор CSV не создаёт дублей и не сбрасывает пароли.

Если Keycloak временно недоступен, задание остаётся в БД и повторяется. Если
результат создания неизвестен и email уже занят, проверьте UUID и роль в Keycloak,
выполните явную привязку и только затем повторите failed-задание.

## 6. Проверить всё автоматически

Полная проверка создаёт свои аккаунты и брони, временно выключает Keycloak и
при --restart останавливает/запускает весь выбранный project. Для неё используйте
отдельное окружение и свободные порты, а не стенд с рабочими данными.

Windows PowerShell:

```powershell
py -3 scripts/init_env.py --output .env.check --web-port 18010 --keycloak-port 18090 --project-name gstu-demo-verify-local
docker compose --env-file .env.check up -d --build --wait --wait-timeout 300
py -3 scripts/smoke_demo.py --env-file .env.check --restart
```

Linux:

```bash
python3 scripts/init_env.py --output .env.check --web-port 18010 --keycloak-port 18090 --project-name gstu-demo-verify-local
docker compose --env-file .env.check up -d --build --wait --wait-timeout 300
python3 scripts/smoke_demo.py --env-file .env.check --restart
```

Ожидаются строки OK и `complete demonstration passed`. Для повторного прогона
того же изолированного project добавьте --reset-demo-admin: первый тест уже сменил
пароль начального admin. Этот флаг доступен только именам gstu-demo-verify-*.
Модульные проверки с отдельной БД описаны в [checks.md](checks.md).

## 7. Остановить и снова запустить

```text
docker compose down
docker compose up -d --wait --wait-timeout 300
```

Данные останутся в volume demo_data_v2. Не добавляйте --volumes для обычной
остановки. Если использовали отдельный env-файл, указывайте его в обеих командах.
Новая сборка после обновления кода: up -d --build --wait --wait-timeout 300.

## 8. Разобраться с ошибкой

```text
docker compose ps --all
docker compose logs --tail=100 setup
docker compose logs --tail=100 keycloak web worker scheduler
docker compose exec web python manage.py check
```

| Симптом | Что проверить |
| --- | --- |
| docker version не показывает Server | Docker Desktop/daemon запущен, доступ к нему настроен |
| Порт занят | Новое окружение с другими --web-port и --keycloak-port |
| setup завершился с ошибкой | Лог setup: БД, миграции, доступ service client и начальная роль admin |
| Invalid redirect_uri | Адрес localhost и порт совпадают с APP_ORIGIN; callback заканчивается /oidc/callback/ |
| invalid_client после изменения .env | Импорт существующего realm не меняет сохранённые секреты clients |
| CSV failed | Текст ошибки в таблице; перед retry-failed сверьте UUID и доступ к Keycloak |
| POST отклонён после долгого простоя | Обновите страницу, подтвердите вход и повторите действие |
| Скрипт сообщает bash с символом CR | Верните LF у .sh; .gitattributes уже фиксирует этот формат |

Пароли PostgreSQL и секреты clients в существующем volume не меняются от правки
.env. Изменение работающей установки требует отдельного обновления её настроек,
а не удаления volume. [Порядок переноса](migration.md) отделён от чистого запуска.
