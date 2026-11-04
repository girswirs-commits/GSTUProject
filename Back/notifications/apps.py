"""
Конфигурация приложения уведомлений и фоновых задач.
Здесь при запуске сервера Django включается встроенный планировщик задач (APScheduler),
который по ночам автоматически отменяет забытые брони и блокирует должников.
"""

import os
import sys
import logging
from django.apps import AppConfig

logger = logging.getLogger(__name__)


class NotificationsConfig(AppConfig):
    # Стандартные настройки приложения Django
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'notifications'
    verbose_name = 'Фоновые задачи и уведомления'

    def ready(self):
        """
        Метод вызывается Django в момент, когда приложение загружено и готово к работе.
        Здесь запускаем планировщик, но очень аккуратно, чтобы не плодить дубликаты.
        """
        # Проверяем, запущен ли именно веб-сервер, а не команда миграции базы (migrate) или сборки статики
        is_server = False
        for arg in sys.argv:
            if 'runserver' in arg or 'gunicorn' in arg or 'wsgi' in arg:
                is_server = True
                break

        # Если это не сервер (например, запустили тест или миграцию), планировщик нам не нужен
        if not is_server and not os.environ.get('ENABLE_SCHEDULER'):
            return

        # Если сервер запущен в режиме разработки (runserver), Django запускает два процесса (для автоперезагрузки).
        # Нам нужно запустить планировщик только в одном основном процессе, иначе задачи будут выполняться дважды.
        if 'runserver' in sys.argv and os.environ.get('RUN_MAIN') != 'true':
            return

        # Всё в порядке — стартуем фоновые задачи
        self._start_scheduler()

    def _start_scheduler(self):
        """
        Настройка и запуск фонового планировщика APScheduler.
        """
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.triggers.cron import CronTrigger
            from django_apscheduler.jobstores import DjangoJobStore
            from .tasks import expire_no_show_bookings, block_overdue_users

            # Создаем планировщик, работающий в фоновом потоке
            scheduler = BackgroundScheduler()
            # Храним информацию о расписании прямо в базе Django
            scheduler.add_jobstore(DjangoJobStore(), "default")

            # Задача 1: Каждую ночь в 00:05 сгорают брони тех, кто так и не пришел за прибором в назначенный день
            scheduler.add_job(
                expire_no_show_bookings,
                trigger=CronTrigger(hour=0, minute=5),
                id="expire_no_show_bookings",
                max_instances=1,
                replace_existing=True,
            )

            # Задача 2: Каждую ночь в 00:10 проверяем должников (кто взял прибор и не вернул до конца срока)
            # и блокируем им возможность новых броней
            scheduler.add_job(
                block_overdue_users,
                trigger=CronTrigger(hour=0, minute=10),
                id="block_overdue_users",
                max_instances=1,
                replace_existing=True,
            )

            # Запускаем фоновые таймеры
            scheduler.start()
            logger.info("Планировщик фоновых задач APScheduler успешно запущен.")
        except Exception as e:
            logger.warning(f"Не удалось инициализировать APScheduler: {e}")
