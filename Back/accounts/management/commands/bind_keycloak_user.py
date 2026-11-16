"""Явная привязка после сверки UUID, email и ролей через Admin API."""
from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from keycloak.exceptions import KeycloakError

from accounts.roles import application_role
from keycloak_sync.client import get_keycloak_admin


class Command(BaseCommand):
    help = 'Сверить и привязать UUID; без --apply только показать план'

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True)
        parser.add_argument('--sub', required=True, type=UUID)
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--create-admin', action='store_true', help='Разрешить создание первого локального admin')

    def handle(self, *args, **options):
        subject = UUID(str(options['sub']))
        email = options['email'].strip().lower()
        kc = get_keycloak_admin()
        try:
            remote = kc.get_user(str(subject))
            roles = kc.get_realm_roles_of_user(str(subject))
        except KeycloakError as exc:
            raise CommandError('Не удалось сверить UUID и роли через Keycloak Admin API.') from exc
        role_names = [role['name'] for role in roles]
        if remote.get('id') != str(subject) or remote.get('email', '').lower() != email or not remote.get('enabled'):
            raise CommandError('UUID, email или активность Keycloak не совпадают с запросом.')
        if options['create_admin'] and 'admin' not in role_names:
            raise CommandError('Начальный администратор должен иметь роль admin в Keycloak.')
        if not application_role(role_names):
            raise CommandError('У пользователя нет роли приложения.')
        User = get_user_model()
        try:
            with transaction.atomic():
                matches = list(User.objects.select_for_update().filter(email__iexact=email))
                if len(matches) > 1:
                    raise CommandError('Email неоднозначен в локальной БД. Исправьте дубликаты вручную.')
                user = matches[0] if matches else None
                if user is None:
                    if not options['create_admin'] or 'admin' not in role_names:
                        raise CommandError('Сначала импортируйте пользователя или явно создайте первого admin.')
                elif user.keycloak_id not in (None, str(subject)):
                    raise CommandError('Пользователь уже связан с другим UUID. Перепривязка запрещена.')

                if User.objects.filter(keycloak_id=str(subject)).exclude(pk=user.pk if user else None).exists():
                    raise CommandError('UUID уже принадлежит другому локальному пользователю.')

                if not options['apply']:
                    self.stdout.write(f'План: {"создать admin и связать" if user is None else "связать пользователя"}. Изменений нет.')
                    return

                if user is None:
                    user = User.objects.create(
                        id=subject,
                        email=email,
                        keycloak_id=str(subject),
                        role='admin'
                    )
                else:
                    user.keycloak_id = str(subject)
                    user.role = application_role(role_names)
                    user.save(update_fields=['keycloak_id', 'role'])

                self.stdout.write(self.style.SUCCESS(f'Пользователь {email} успешно привязан с UUID {subject}.'))
        except IntegrityError as exc:
            raise CommandError('Не удалось зафиксировать изменения из-за конфликта ограничений базы.') from exc
