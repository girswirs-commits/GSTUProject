import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone
from keycloak_sync.models import SyncJob
from keycloak_sync.worker import process_batch


class Command(BaseCommand):
    help = 'Обрабатывать сохранённые задания Keycloak, без импорта и привязок по одному email'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')
        parser.add_argument('--limit', type=int, default=50)
        parser.add_argument('--poll', type=int, default=5)
        parser.add_argument('--retry-failed', action='store_true')

    def handle(self, *args, **options):
        if options['retry_failed']:
            SyncJob.objects.filter(state=SyncJob.State.FAILED).update(attempts=0, next_retry=timezone.now())
        try:
            while True:
                close_old_connections()
                count = process_batch(limit=max(1, options['limit']))
                if options['once']:
                    self.stdout.write(f'Обработано заданий: {count}.')
                    return
                if count == 0:
                    time.sleep(max(1, options['poll']))
        except KeyboardInterrupt:
            return
