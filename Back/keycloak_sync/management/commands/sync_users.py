from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Совместимое имя для одного прохода сохранённой очереди Keycloak'

    def handle(self, *args, **options):
        call_command('process_sync_jobs', once=True, stdout=self.stdout)
