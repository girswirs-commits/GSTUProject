import secrets

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from keycloak.exceptions import KeycloakError

from keycloak_sync.client import get_keycloak_admin
from keycloak_sync.models import SyncJob


class Command(BaseCommand):
    help = 'Выдать случайный временный пароль импортированному пользователю (показывается только в терминале)'

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True)
        parser.add_argument('--reset', action='store_true', help='Явно разрешить повторную выдачу пароля')

    def handle(self, *args, **options):
        with transaction.atomic():
            users = list(get_user_model().objects.select_for_update().filter(email__iexact=options['email']))
            if len(users) != 1:
                raise CommandError('Нужен ровно один локальный пользователь.')
            user = users[0]
            if not user.profile.keycloak_id or user.profile.is_admin:
                raise CommandError('Команда предназначена для синхронизированных обычных пользователей CSV.')
            job = SyncJob.objects.filter(user=user, state=SyncJob.State.SYNCED).first()
            if not job:
                raise CommandError('Сначала завершите синхронизацию пользователя.')
            if job.credentials_issued_at and not options['reset']:
                raise CommandError('Пароль уже выдавался. Для повторной выдачи нужен --reset.')
            kc = get_keycloak_admin()
            password = secrets.token_urlsafe(24)
            try:
                remote = kc.get_user(str(user.profile.keycloak_id))
                if remote.get('email', '').lower() != user.email.lower():
                    raise CommandError('Email в Keycloak изменён. Сначала сверьте профиль.')
                kc.set_user_password(str(user.profile.keycloak_id), password, temporary=True)
            except KeycloakError as exc:
                raise CommandError('Не удалось выдать временный пароль через Keycloak.') from exc
            job.credentials_issued_at = timezone.now()
            job.save(update_fields=['credentials_issued_at', 'updated_at'])
        self.stdout.write(password)
