"""
Консольная команда 'python manage.py wait_for_db'.
Нужна для Docker Compose: при старте контейнеров Django запускается быстро,
а PostgreSQL может запускаться несколько секунд.
Команда аккуратно ждет готовности базы перед тем, как применять миграции.
"""

import time
from django.core.management.base import BaseCommand
from django.db import connections
from django.db.utils import OperationalError


class Command(BaseCommand):
    help = 'Ожидает готовности базы данных PostgreSQL перед запуском миграций'

    def handle(self, *args, **options):
        self.stdout.write("Ожидание доступности базы данных PostgreSQL...")
        db_conn = None

        # Делаем до 30 попыток с интервалом в 1 секунду
        for i in range(30):
            try:
                # Пробуем открыть курсор в базе
                db_conn = connections['default']
                db_conn.cursor()
                break
            except OperationalError:
                self.stdout.write(f"База данных пока недоступна (попытка {i + 1}/30)... Ожидание 1 сек.")
                time.sleep(1)

        if db_conn:
            self.stdout.write(self.style.SUCCESS("✓ База данных PostgreSQL готова к работе!"))
        else:
            self.stderr.write(self.style.ERROR("✗ Не удалось подключиться к базе данных за 30 секунд."))
