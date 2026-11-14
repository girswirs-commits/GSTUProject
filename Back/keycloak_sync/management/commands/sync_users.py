"""
Консольная команда Django для синхронизации пользователей с Keycloak (python manage.py sync_users).
Она берет всех пользователей, которые есть в нашей базе данных Django,
и проверяет/создает их в Keycloak, назначая правильные роли и запоминая их Keycloak ID.
"""

from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from keycloak_sync.client import get_keycloak_admin
from keycloak_sync.services import upsert_user
from keycloak_sync.exceptions import KeycloakSyncError

# Получаем актуальную модель пользователя
User = get_user_model()


class Command(BaseCommand):
    # Описание команды для справки в консоли (--help)
    help = 'Пакетная синхронизация локальных пользователей Django с сервером Keycloak'

    def add_arguments(self, parser):
        # Добавляем флаг --dry-run, чтобы можно было запустить 'вхолостую' и посмотреть, что произойдет
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Режим имитации: проверка без реального изменения данных в Keycloak и базе',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        if dry_run:
            self.stdout.write(self.style.WARNING("=== ЗАПУСК В РЕЖИМЕ DRY-RUN (ИМИТАЦИЯ) ==="))
        else:
            self.stdout.write(self.style.SUCCESS("=== ЗАПУСК ПАКЕТНОЙ СИНХРОНИЗАЦИИ С KEYCLOAK ==="))

        # Если это не имитация, подключаемся к Keycloak через админский API
        keycloak_admin = None
        if not dry_run:
            try:
                keycloak_admin = get_keycloak_admin()
            except Exception as e:
                self.stderr.write(self.style.ERROR(f"Не удалось подключиться к Keycloak Admin API: {e}"))
                return

        # Достаем всех локальных пользователей из нашей базы данных
        users = User.objects.all().select_related('profile')
        total_count = users.count()
        synced_count = 0
        error_count = 0

        self.stdout.write(f"Найдено локальных пользователей: {total_count}")

        # Проходимся по каждому пользователю
        for user in users:
            email = user.email
            if not email:
                self.stdout.write(self.style.WARNING(f"Пропуск пользователя ID={user.id}: отсутствует email"))
                continue

            first_name = user.first_name or ''
            last_name = user.last_name or ''
            role = user.profile.role if hasattr(user, 'profile') else ('admin' if user.is_staff else 'user')

            # В режиме имитации просто выводим, что мы собирались бы сделать
            if dry_run:
                self.stdout.write(
                    f"[DRY-RUN] Пользователь {email} ({first_name} {last_name}) -> Роль: '{role}'"
                )
                synced_count += 1
                continue

            # Реальная синхронизация: отправляем запрос в Keycloak
            try:
                user_id = upsert_user(
                    keycloak_admin=keycloak_admin,
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    role=role
                )
                # Сохраняем полученный из Keycloak UUID в профиле пользователя у нас в базе
                if hasattr(user, 'profile') and user.profile.keycloak_id != user_id:
                    user.profile.keycloak_id = user_id
                    user.profile.save(update_fields=['keycloak_id'])

                synced_count += 1
                self.stdout.write(self.style.SUCCESS(f"✓ Синхронизирован: {email} (ID: {user_id})"))
            except KeycloakSyncError as exc:
                error_count += 1
                self.stderr.write(self.style.ERROR(f"✗ Ошибка синхронизации {email}: {exc}"))

        # Выводим красивый отчет о результатах работы
        self.stdout.write(self.style.SUCCESS("\n=== ИТОГ СИНХРОНИЗАЦИИ ==="))
        self.stdout.write(f"Всего пользователей: {total_count}")
        self.stdout.write(f"Успешно обработано: {synced_count}")
        self.stdout.write(f"Ошибок: {error_count}")
