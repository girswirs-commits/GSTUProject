"""Единственный явный процесс ночных заданий, отдельно от web workers."""
import signal

from apscheduler.schedulers.blocking import BlockingScheduler
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django_apscheduler.jobstores import DjangoJobStore, register_events
from django_apscheduler.util import close_old_connections

from notifications.tasks import block_overdue_users, expire_no_show_bookings


# Обёртки закрывают устаревшие соединения в потоках заданий.
@close_old_connections
def expire_bookings():
    expire_no_show_bookings()


@close_old_connections
def block_users():
    block_overdue_users()


class Command(BaseCommand):
    help = 'Запустить отдельный процесс ночных заданий (один экземпляр)'

    def handle(self, *args, **options):
        # Отдельное соединение удерживает lock, пока жив процесс scheduler.
        # Его не затрагивают close_old_connections в потоках заданий.
        import psycopg2
        lock = psycopg2.connect(**connection.get_connection_params())
        lock.autocommit = True
        try:
            with lock.cursor() as cursor:
                cursor.execute('SELECT pg_try_advisory_lock(%s)', [719024613])
                if not cursor.fetchone()[0]:
                    raise CommandError('Планировщик уже запущен для этой БД.')
            scheduler = BlockingScheduler(timezone=settings.TIME_ZONE)
            scheduler.add_jobstore(DjangoJobStore(), 'default')
            for job_id, func, minute in (
                ('expire_no_show_bookings', expire_bookings, 5),
                ('block_overdue_users', block_users, 10),
            ):
                scheduler.add_job(
                    func, 'cron', hour=0, minute=minute, id=job_id,
                    max_instances=1, replace_existing=True, coalesce=True,
                    misfire_grace_time=3600,
                )
            register_events(scheduler)
            def stop(signum, frame):
                raise SystemExit(0)
            signal.signal(signal.SIGTERM, stop)
            self.stdout.write('Планировщик запущен: 00:05 и 00:10 Europe/Minsk.')
            try:
                scheduler.start()
            except (KeyboardInterrupt, SystemExit):
                pass
            finally:
                if scheduler.running:
                    scheduler.shutdown(wait=True)
        finally:
            lock.close()
