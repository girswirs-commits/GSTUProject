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

## Роли и административные права

Сохраняются роли README: user и admin. Новых ролей и миграции ролей нет.
Роль приходит из Keycloak при входе; email не даёт привилегий.
admin получает is_staff и группу «Администраторы оборудования», без superuser.
Группа разрешает редактировать каталог, рассматривать заявки, просматривать брони
и блокировать профили. Выдача и возврат доступны через журнал приложения.
Пароли, UUID, роли, группы Django и права пользователей через эту группу не меняются.

При следующем успешном OIDC-обмене права полностью приводятся к роли:
старые группы и прямые Django permissions снимаются, is_superuser всегда false.
При отсутствии роли приложения вход отклоняется. Открытые сессии подтверждают полномочия через OIDC не реже одного раза
в 5 минут и до истечения ID token.

README отводит 3 календарных дня роли user и 14 дней роли admin.
В FT_NFT_trebovaniya.md п. 2.3 указаны 3 рабочих дня студенту и 14 дней преподавателю,
но п. 3.2 и раздел 8 описывают только пользователя и администратора.
Это расхождение требует отдельного согласования бизнес-правил. В этой итерации
сроки и модель ролей оставлены как в README и существующем приложении.

## Проверка OIDC ID token

Для закреплённой mozilla-django-oidc 5.0.2 приложение дополняет проверку подписи
проверками внешнего issuer, audience gstu-app, exp, iat, UUID sub и nonce
из серверной сессии. Алгоритм только RS256; для нескольких audience нужен
azp=gstu-app. Неподписанные токены не принимаются. Состояние state и PKCE S256
обслуживает библиотека. sub userinfo обязан совпасть с проверенным ID token.
Ошибка userinfo останавливает вход; роли берутся из проверенного ID token.

OIDC_VERIFY_SSL по умолчанию true, OIDC_TIMEOUT=10 секунд. Для локального HTTP
не требуется отключать TLS verify. Внешний issuer берётся из KEYCLOAK_SERVER_URL,
серверные endpoints могут использовать отдельный KEYCLOAK_INTERNAL_URL.
Время на компьютере должно быть синхронизировано. Тесты подписывают настоящие
RSA JWT и проверяют неверные подпись, алгоритм, issuer, audience, nonce, exp, sub
и обязательные claims. Это не заменяет проверку полного входа с Keycloak.

## Сессионный вход и выход

Локальный ModelBackend и password-вход отключены. Django admin использует
тот же OIDC-вход. Ошибки state и токенов возвращают 400; сетевые ошибки OIDC
возвращают 503 и завершают локальную сессию. Повтор callback не обходит state.
next проверяется по хосту и схеме; callback возвращает обычный redirect.

Выход /accounts/logout/ и /admin/logout/ принимает только POST с CSRF,
завершает сессию Django и направляет браузер на logout Keycloak.
APP_ORIGIN задаёт разрешённый адрес возврата, по умолчанию http://localhost:8000.
При смене адреса приложения также измените post_logout_redirect_uri клиента Keycloak.

Через 5 минут GET выполняет тихое подтверждение через Keycloak с prompt=none
и PKCE. Изменяющий запрос со старыми полномочиями получает 403 до выполнения
действия: обновите страницу для подтверждения входа и повторите отправку.
Отзыв роли вступает в силу при подтверждении; push-logout здесь не реализован.

## Действия с бронями

Отмена, выдача и возврат принимают только POST с CSRF. GET возвращает 405.
Пользователь может отменить только свою активную бронь; чужая возвращает 404.
Выдача и возврат доступны только admin. Переходы active -> issued -> returned
проверяются под блокировкой строки. Возврат невыданной брони не выполняется.
Блокировка пользователя не мешает отмене или приёму оборудования обратно.

## Служебный клиент и явная привязка

Служебные операции используют confidential client `gstu-provisioner` в realm
`gstu`, grant `client_credentials`, без username/password master.
Переменные: KEYCLOAK_SERVICE_CLIENT_ID и KEYCLOAK_SERVICE_CLIENT_SECRET.
У клиента включён service account, выключены browser flow и password grant.
Service account получает только manage-users, query-users, view-realm клиента
realm-management. Управление настройками realm ему не выдаётся.
Эти регистрации будут включены в отдельный образ Keycloak следующим блоком.
До его подключения настройте этот service client вручную в Keycloak.

Первый admin должен существовать в Keycloak с ролью admin. Укажите его email
в APP_ADMIN_EMAIL, затем выполните после миграций:

```text
docker compose run --rm web python manage.py bootstrap_admin
docker compose run --rm web python manage.py bootstrap_admin --apply
```

Без --apply выводится только план. Для существующего локального пользователя
без привязки сверяйте UUID вручную в Keycloak и передавайте явно:

```text
docker compose run --rm web python manage.py bind_keycloak_user --email person@example.test --sub UUID
docker compose run --rm web python manage.py bind_keycloak_user --email person@example.test --sub UUID --apply
```

Команда проверяет UUID, email, активность и роль через аутентифицированный
Admin API. Уже связанный профиль не перепривязывается. Другому профилю нельзя
назначить занятый UUID. Это контролируемый перенос существующих пользователей,
а не поиск по email при каждом входе. Локальные User.id сохраняются.

## Образ Keycloak

```text
docker build -f keycloak/Dockerfile -t gstu-keycloak:26.8.1 .
```

Исходник keycloak/gstu-realm.jsonc содержит комментарии отдельными строками //.
Dockerfile преобразует его в JSON и собирает оптимизированный Keycloak 26.8.1.
В образ включены только шаблоны ${...}, секреты подставляет Keycloak при запуске.
entrypoint проверяет непустые секреты и допустимый формат подстановки.
Роли приложения user/admin, browser client gstu-app, service client gstu-provisioner.
Саморегистрация и password grant выключены, browser flow требует PKCE S256.
Callback APP_ORIGIN/oidc/callback/ и logout APP_ORIGIN/ заданы точно.

Старый realm-export.json и исходный Compose пока сохранены для действующих
установок. Новый образ будет подключён следующим инфраструктурным блоком.
Импорт не перезаписывает существующий realm. Для действующего стенда нужен
отдельный план изменения clients/roles и сохранение UUID, без удаления БД.

На изолированном project проверены сборка, импорт gstu, client_credentials,
запрет служебному клиенту менять realm (403), bootstrap_admin --apply,
вход по email с обязательной сменой первого пароля, настоящий Code + PKCE,
криптографическая проверка ID token в Django и доступ к /admin/ и CSV через
Django session. После POST + CSRF logout локальные закрытые страницы требуют входа.

## CSV и сохранённая очередь

CSV принимает email, first_name, last_name, role=user и необязательный group_name.
Лимит 5 МБ и 1000 записей, UTF-8/BOM или cp1251, запятая или точка с запятой.
Пароли и роль admin в CSV запрещены. Администратор добавляется отдельно в Keycloak
и привязывается явной командой. Неполные строки, лишние значения, повтор email
без учёта регистра, повтор заголовков и слишком длинные поля отклоняются.
При ошибке файл не сохраняется. Локальные пароли unusable.

Импорт в одной транзакции сохраняет пользователей и SyncJob, без HTTP к Keycloak.
Страница CSV показывает последние 100 заданий, состояние, попытки и ошибку.
Рабочий процесс и разовый проход:

```text
docker compose run --rm web python manage.py process_sync_jobs
docker compose run --rm web python manage.py process_sync_jobs --once
docker compose run --rm web python manage.py process_sync_jobs --once --retry-failed
```

Состояния pending/synced/failed, до 10 автоматических попыток с задержкой
2, 4, 8 секунд и далее до 300 секунд. Конфликт чужого email или UUID требует
ручной сверки и не повторяется автоматически. После исправления используйте
--retry-failed. Старое имя sync_users выполняет один проход сохранённой очереди.

Известный UUID используется напрямую. Если при неизвестном результате создания
повтор обнаружил занятый email, задание остановится для ручной сверки.
Проверьте пользователя и UUID в Keycloak, назначьте роль user при необходимости,
затем выполните bind_keycloak_user с явным UUID и --apply и повторите очередь.
Совпадение одного email не даёт права автоматически связать аккаунт.
Группа объявлена в User Profile Keycloak явно и передаётся в OIDC как group_name.

Без SMTP первичный доступ выдаёт оператор в своём терминале:

```text
docker compose run --rm web python manage.py set_initial_password --email person@example.test
```

Команда печатает индивидуальный случайный временный пароль. Передайте его
пользователю защищённым способом; при первом входе Keycloak требует смену.
Пароль не сохраняется в Django, outbox или отчёте CSV. Для повторной выдачи
нужен явный --reset. Повтор CSV не сбрасывает пароль и сохраняет UUID и User.id.
