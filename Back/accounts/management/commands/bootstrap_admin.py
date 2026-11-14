from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from keycloak.exceptions import KeycloakError

from keycloak_sync.client import get_keycloak_admin


class Command(BaseCommand):
    help = 'Привязать начального admin из APP_ADMIN_EMAIL после импорта realm'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        email = settings.APP_ADMIN_EMAIL.strip().lower()
        if not email:
            raise CommandError('Задайте APP_ADMIN_EMAIL.')
        try:
            users = get_keycloak_admin().get_users({'email': email, 'exact': True})
        except KeycloakError as exc:
            raise CommandError('Не удалось найти начального admin через Keycloak Admin API.') from exc
        if len(users) != 1:
            raise CommandError('Нужен ровно один начальный admin с заданным email в Keycloak.')
        call_command('bind_keycloak_user', email=email, sub=users[0]['id'],
                     apply=options['apply'], create_admin=True, stdout=self.stdout)
