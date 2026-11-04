"""
Основная логика импорта пользователей из файла CSV.
Здесь мы берем проверенные строки из файла и:
1. Создаем или обновляем пользователя в локальной базе данных Django.
2. Отправляем эти же данные в Keycloak, чтобы человек мог сразу входить через единый вход (SSO).
Процесс устроен так, что если с одним пользователем или с Keycloak возникнет заминка,
остальные пользователи всё равно спокойно запишутся.
"""

import logging
from django.contrib.auth import get_user_model
from django.db import transaction
from .parsers import parse_and_validate_csv
from keycloak_sync.client import get_keycloak_admin
from keycloak_sync.services import upsert_user
from keycloak_sync.exceptions import KeycloakSyncError

logger = logging.getLogger(__name__)
User = get_user_model()


def import_users_from_csv(csv_file):
    """
    Выполняет полный цикл импорта:
    - Прогоняет файл через парсер.
    - Подключается к Keycloak (если доступен).
    - В цикле создает/обновляет пользователей в Django и Keycloak.
    - Собирает подробный отчет о том, кто добавлен, кто обновлен, а у кого были ошибки.
    """
    # Сначала проверяем файл на ошибки форматирования
    rows, validation_errors = parse_and_validate_csv(csv_file)
    if validation_errors:
        # Если есть ошибки структуры — прекращаем работу и возвращаем их пользователю
        return {
            'success': False,
            'errors': validation_errors,
            'total': 0,
            'created_django': 0,
            'updated_django': 0,
            'synced_keycloak': 0,
            'keycloak_errors': [],
        }

    # Пробуем подключиться к Keycloak
    keycloak_admin = None
    keycloak_available = False
    try:
        keycloak_admin = get_keycloak_admin()
        keycloak_available = True
    except Exception as exc:
        logger.warning(f"Keycloak недоступен во время импорта CSV: {exc}")

    # Счетчики для итоговой статистики
    created_django = 0
    updated_django = 0
    synced_keycloak = 0
    keycloak_errors = []
    processed_details = []

    # Обрабатываем каждого пользователя из файла
    for row in rows:
        email = row['email']
        first_name = row['first_name']
        last_name = row['last_name']
        role = row['role']
        group_name = row['group_name']
        password = row['password']

        # 1. Сохраняем пользователя в локальную базу Django (внутри защищенной транзакции)
        with transaction.atomic():
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    'username': email,
                    'first_name': first_name,
                    'last_name': last_name,
                }
            )

            if created:
                # Новый пользователь
                if password:
                    user.set_password(password)
                else:
                    user.set_unusable_password()
                created_django += 1
                action_text = "Создан в Django"
            else:
                # Уже существующий — обновляем имя и пароль, если они изменились
                user.first_name = first_name
                user.last_name = last_name
                if password:
                    user.set_password(password)
                user.save()
                updated_django += 1
                action_text = "Обновлен в Django"

            # Синхронизируем права доступа (is_staff дает доступ к админским разделам)
            is_admin = (role == 'admin')
            user.is_staff = is_admin
            user.save(update_fields=['is_staff', 'first_name', 'last_name'])

            # Обновляем профиль (роль и учебная группа)
            profile = user.profile
            profile.role = role
            if group_name:
                profile.group_name = group_name
            profile.save()

        # 2. Отправляем пользователя в Keycloak, чтобы он мог логиниться через OIDC SSO
        kc_status = "Keycloak недоступен"
        if keycloak_available and keycloak_admin:
            try:
                user_id = upsert_user(
                    keycloak_admin=keycloak_admin,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    role=role,
                    password=password if password else None
                )
                # Сохраняем в профиле пользователя его ID из Keycloak
                profile.keycloak_id = user_id
                profile.save(update_fields=['keycloak_id'])
                synced_keycloak += 1
                kc_status = f"Синхронизирован (ID: {user_id})"
            except KeycloakSyncError as exc:
                err_msg = f"{email}: {exc}"
                keycloak_errors.append(err_msg)
                kc_status = f"Ошибка: {exc}"
                logger.error(f"Ошибка синхронизации с Keycloak для {email}: {exc}")
        elif not keycloak_available:
            keycloak_errors.append(f"{email}: Сервер Keycloak временно недоступен.")

        # Добавляем строчку в итоговую таблицу отчета
        processed_details.append({
            'email': email,
            'name': f"{first_name} {last_name}",
            'role': role,
            'django_status': action_text,
            'keycloak_status': kc_status,
        })

    # Возвращаем полный результат для отображения на странице
    return {
        'success': True,
        'errors': [],
        'total': len(rows),
        'created_django': created_django,
        'updated_django': updated_django,
        'synced_keycloak': synced_keycloak,
        'keycloak_errors': keycloak_errors,
        'details': processed_details,
    }
