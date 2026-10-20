from django.apps import AppConfig

class NotificationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'notifications'

    def ready(self):
        import os
        # Предотвращаем двойной запуск scheduler при runserver в режиме autoreload
        if os.environ.get('RUN_MAIN') == 'true':
            from apscheduler.schedulers.background import BackgroundScheduler
            from notifications.tasks import check_no_show_bookings, check_overdue_and_autoblock

            scheduler = BackgroundScheduler()
            # Проверка неявки каждые 15 минут
            scheduler.add_job(check_no_show_bookings, 'interval', minutes=15)
            # Проверка просрочки 1 раз в день
            scheduler.add_job(check_overdue_and_autoblock, 'cron', hour=1)
            scheduler.start()