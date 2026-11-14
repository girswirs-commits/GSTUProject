# Проверки приложения

Проверки выполняются в отдельном Compose project. Порты БД не публикуются,
volume рабочего стенда не используется. Нужны Docker Compose и Python 3.10+.

Linux:

```bash
export CHECK_DB_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
export CHECK_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(48))')
docker compose -p gstu-check -f compose.check.yaml run --build --rm checks
```

Windows PowerShell (Docker Desktop, Linux containers):

```powershell
$env:CHECK_DB_PASSWORD = py -3 -c "import secrets; print(secrets.token_hex(32))"
$env:CHECK_SECRET_KEY = py -3 -c "import secrets; print(secrets.token_hex(48))"
docker compose -p gstu-check -f compose.check.yaml run --build --rm checks
```

Ожидается: `No broken requirements found`, `System check identified no issues`,
миграции `OK`, `No changes detected`, тесты `OK`. Пароли нужны только этому
проверочному project. Для повторного запуска с существующим volume сохраните
те же переменные в текущем терминале.

Остановка с сохранением тестовых данных:

```text
docker compose -p gstu-check -f compose.check.yaml down
```

Чтобы проверить миграции на новой пустой БД, выберите новый `-p`, например
`gstu-check-2`. Не удаляйте volume работающего стенда для проверки миграций.

14 ноября 2026 года исходный код main 0096a6d проверен на Python 3.12,
Django 6.1.3 и PostgreSQL 16: чистые миграции, check, отсутствие изменений моделей,
создание каталога и брони, открытые страницы и сессионные страницы работают.
Это не проверка реального OIDC-входа: Keycloak в этих тестах не запущен.
Полный проверенный Python-набор зафиксирован в `Back/requirements.txt`,
исходные ограничения сохранены в `Back/requirements.in`.

## Фоновые задания

Загрузка Django и команды check/migrate не запускают фоновые таймеры.
На существующем стенде после миграций запустите один отдельный процесс:

```text
docker compose run --rm web python manage.py run_scheduler
```

Команда работает до остановки Ctrl+C. Второй экземпляр для той же БД
завершается с ошибкой. PostgreSQL advisory lock освобождается при завершении
процесса. Расписание прежнее: 00:05 и 00:10 по Europe/Minsk.

## Переход старых привязок на UUID

Перед миграциями существующего стенда сделайте резервную копию БД, затем:

```text
docker compose run --rm web python manage.py audit_keycloak_ids
docker compose run --rm web python manage.py migrate --noinput
```

Первая команда только читает данные и сообщает номера конфликтующих профилей.
Миграция 0002 повторно проверяет все значения: пустые строки становятся NULL,
валидные UUID нормализуются, дубликаты и невалидные значения останавливают
миграцию целиком. Исправляйте конфликты после ручной сверки с Keycloak;
автоматической перепривязки по email нет. Локальные User.id и история сохраняются.

Вход ищет только по UUID из проверенного sub. Неизвестный UUID не получает
доступ даже при совпавшем email. Профили без UUID остаются без OIDC-доступа
до контролируемой привязки. Изменение email у известного UUID сохраняет профиль;
конфликт с другим локальным email отклоняет вход.
