"""Read-only проверка старого CharField до применения UUID-миграции."""
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = 'Проверить старые привязки Keycloak перед migrate, без изменений'

    def handle(self, *args, **options):
        seen, errors, empty, total = {}, [], 0, 0
        # Raw SQL работает и до миграции CharField -> UUIDField.
        with connection.cursor() as cursor:
            cursor.execute('SELECT id, keycloak_id FROM accounts_userprofile ORDER BY id')
            for pk, raw in cursor:
                total += 1
                if raw is None or not str(raw).strip():
                    empty += 1
                    continue
                try:
                    value = UUID(str(raw).strip())
                except ValueError:
                    errors.append(f'Профиль {pk}: невалидный UUID')
                    continue
                if value in seen:
                    errors.append(f'Профили {seen[value]}, {pk}: повтор UUID')
                seen[value] = pk
        for error in errors:
            self.stderr.write(error)
        self.stdout.write(f'Профилей: {total}; без UUID: {empty}; ошибок: {len(errors)}.')
        if errors:
            raise CommandError('Исправьте конфликты вручную после сверки с Keycloak. Данные не изменены.')
