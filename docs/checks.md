# Проверки

## Чистая сборка и тесты

Проверки используют отдельный Compose project и свой volume без опубликованных
портов. Не запускайте их на рабочей БД. Версии Python-зависимостей полностью
зафиксированы в Back/requirements.txt; исходные ограничения - requirements.in.

Linux:

```bash
export CHECK_DB_PASSWORD=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
export CHECK_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(48))')
docker compose -p gstu-check -f compose.check.yaml run --build --rm checks
```

Windows PowerShell:

```powershell
$env:CHECK_DB_PASSWORD = py -3 -c "import secrets; print(secrets.token_hex(32))"
$env:CHECK_SECRET_KEY = py -3 -c "import secrets; print(secrets.token_hex(48))"
docker compose -p gstu-check -f compose.check.yaml run --build --rm checks
```

Ожидается: pip check без ошибок, manage.py check без замечаний, миграции OK,
makemigrations --check --dry-run сообщает No changes detected, тесты OK.
Для нового пустого volume выберите другое -p. Для повторного запуска текущего
project сохраните те же CHECK_* в терминале. Остановка сохраняет данные:

```text
docker compose -p gstu-check -f compose.check.yaml down
```

## Что проверяют тесты

- Открытые и закрытые маршруты, сессии и PostgreSQL ExclusionConstraint.
- Уникальность UUID, пустые/невалидные/повторные старые UUID до смены типа.
- Новый sub с прежним email не получает старый профиль; смена email сохраняет ID.
- Отзыв staff/superuser/permissions, отсутствие административного email-исключения.
- Подпись RSA, алгоритм, issuer, audience, azp, exp, iat, nonce и UUID sub.
- state и PKCE verifier в сессии, replay callback, sub userinfo и сетевой сбой.
- Безопасный next, отказ локального пароля, SSO админки, POST/CSRF logout.
- Просроченный GET подтверждает вход, POST со старыми полномочиями отклоняется.
- GET не отменяет/выдаёт/возвращает бронь, чужие действия закрыты.
- CSV без паролей, лимиты, неполные строки и дубликаты, невозможность изменить admin.
- Атомарность User + outbox, сетевые повторы, остановка при неизвестном результате
  создания, явная ручная привязка и продолжение без дубля.
- Временный пароль не попадает в User/outbox, повтор CSV не сбрасывает пароль.
- Worker пропускает пользователя, заблокированного другим процессом PostgreSQL.
- Перенос User/Profile через fixture сохраняет PK и UUID.

HTML-страницы используют session authentication. Без входа они перенаправляют
на login; Bearer API и отдельного frontend-приложения здесь нет.

## Полный демонстрационный сценарий

На новом изолированном project выполните команды из раздела README
«Сквозная проверка на новом стенде». Скрипт scripts/smoke_demo.py выполняет
реальный Code + PKCE через HTML-формы Keycloak и callback работающего Django.
Он проверяет:

| Действие | Результат |
| --- | --- |
| Все компоненты и /health/ | Сервисы работают, web видит БД |
| Доступ между схемами от ролей приложений | Запрещён в обе стороны |
| Изменение realm через gstu-provisioner | 403 |
| Первый вход admin по email | Обязательная смена пароля, доступ к Django admin |
| Статика под Gunicorn | CSS доступен через WhiteNoise |
| Загрузка CSV через браузерную форму | Созданы задания, worker завершает их |
| Повтор импорта | Прежние UUID и локальные ID, нет дублей |
| Вход обычного пользователя | Смена временного пароля, CSV/admin недоступны |
| Бронь, выдача, возврат и отмена | Работают через POST + CSRF |
| Чужая бронь, действия обычного пользователя | 404/403, данные не меняются |
| Изменение email в Keycloak | Прежние sub, User.id и история |
| Отзыв роли admin | После входа staff и административный доступ сняты |
| Выключение Keycloak во время импорта | Задание сохранено и продолжено после восстановления |
| Logout | Django и Keycloak снова требуют вход |
| Полный down/up с --restart | ID, UUID, каталог и брони сохраняются |
| Scheduler | Зарегистрированы две задачи, web не запускает таймеры |

Скрипт оставляет созданные тестовые записи в тестовом volume. Существующий
обычный стенд для этих проверок не используйте. Пароли и токены не выводятся.
Для повторного прогона изолированного gstu-demo-verify-* поддерживается
--reset-demo-admin. Во время сценария сохраняйте тот же env-файл.

## Служебный клиент и явная привязка

gstu-app обслуживает вход человека, gstu-provisioner - только client_credentials.
У служебного клиента manage-users, query-users и view-realm; права менять realm
не выдаются. Master username/password в Django не используются.
Первый admin должен существовать в Keycloak с ролью admin:

```text
docker compose exec web python manage.py bootstrap_admin
docker compose exec web python manage.py bootstrap_admin --apply
```

Без --apply выводится только план. Для существующего пользователя без UUID
проверьте email, UUID и роль в Keycloak и укажите UUID явно:

```text
docker compose exec web python manage.py bind_keycloak_user --email person@example.test --sub UUID
docker compose exec web python manage.py bind_keycloak_user --email person@example.test --sub UUID --apply
```

Проверяются UUID, email, активность и роль через Admin API. Уже занятый UUID
или существующая другая привязка отклоняются. Команда сохраняет локальный User.id.
При конфликте неизвестного создания через CSV сначала назначьте в Keycloak роль
user, если создание успело завершиться до назначения роли. Затем выполните
явную привязку и process_sync_jobs --once --retry-failed.

## Проверка OIDC

Для закреплённой mozilla-django-oidc 5.0.2 приложение дополняет библиотеку
проверками внешнего issuer и audience gstu-app. Допускается только RS256,
обязательны exp/iat/sub/nonce. Для нескольких audience нужен azp=gstu-app.
sub userinfo должен совпасть с проверенным ID token, роли берутся из ID token.
Сетевого fallback на неподтверждённые данные нет. TLS verify включён, timeout 10 с.

Ошибка подписи/claims/state и отказ token endpoint дают 400. Сетевая недоступность
даёт 503 и закрывает локальную сессию. Открытые сессии подтверждают полномочия
каждые 5 минут и до истечения ID token; push-logout не реализован.

## Результаты проверки

14 ноября 2026 года, Linux, Docker Engine 28.5.0 и Compose 5.6.1:

- Python 3.12, Django 6.1.3, полный закреплённый набор зависимостей, WhiteNoise 6.12.0.
- PostgreSQL 17.11 и Keycloak 26.8.1, новая БД и новый изолированный volume.
- Чистая сборка, миграции от ограниченной роли gstu_app, pip check, check,
  makemigrations --check --dry-run и 61 тест прошли.
- Полный HTTP-сценарий с CSV, бронированием, отказом Keycloak и сохранностью
  данных после down/up прошёл на изолированном project.
- Генератор окружения не перезаписывает существующий файл; на Linux права 0600.

Команды PowerShell и ASCII-имена скриптов подготовлены для Windows. Нативный
запуск Windows в этой среде не выполнялся. Shell-скрипты исполняются внутри
Linux-контейнеров, .gitattributes фиксирует LF. Сам smoke использует только
стандартную библиотеку Python и Docker CLI.
