"""CSV сохраняет пользователей и durable задания в одной транзакции, без HTTP."""
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models.functions import Lower
from django.utils import timezone

from keycloak_sync.models import SyncJob
from .parsers import parse_and_validate_csv

User = get_user_model()


def import_users_from_csv(csv_file):
    rows, errors = parse_and_validate_csv(csv_file)
    report = {'success': False, 'errors': errors, 'total': len(rows), 'created_django': 0,
              'updated_django': 0, 'queued': 0, 'details': []}
    if errors:
        return report
    try:
        with transaction.atomic():
            # Все preflight-проверки выполняются до первой записи.
            existing = {}
            matches_by_email = {}
            locked = User.objects.annotate(import_email=Lower('email')).filter(
                import_email__in=[row['email'] for row in rows],
            ).select_related('profile').select_for_update(of=('self',)).order_by('pk')
            for user in locked:
                matches_by_email.setdefault(user.email.lower(), []).append(user)
            for row in rows:
                matches = matches_by_email.get(row['email'], [])
                if len(matches) > 1 or any(user.profile.is_admin for user in matches):
                    report['errors'].append(f"Email {row['email']}: неоднозначный пользователь или профиль администратора.")
                existing[row['email']] = matches[0] if matches else None
            if report['errors']:
                return report
            for row in rows:
                user = existing[row['email']]
                created = user is None
                if created:
                    user = User.objects.create_user(email=row['email'], username=f'csv_{uuid4()}')
                profile = user.profile
                changed = created or (user.first_name, user.last_name, profile.group_name or '') != (
                    row['first_name'], row['last_name'], row['group_name'],
                )
                user.first_name, user.last_name = row['first_name'], row['last_name']
                if user.has_usable_password():
                    user.set_unusable_password()
                user.save(update_fields=['first_name', 'last_name', 'password'])
                profile.role = 'user'
                profile.group_name = row['group_name']
                profile.save(update_fields=['role', 'group_name'])
                job, new_job = SyncJob.objects.get_or_create(user=user)
                if changed or new_job or job.state == SyncJob.State.FAILED:
                    job.state = SyncJob.State.PENDING
                    job.attempts, job.last_error, job.next_retry = 0, '', timezone.now()
                    job.save()
                report['created_django' if created else 'updated_django'] += 1
                report['queued'] += job.state == SyncJob.State.PENDING
                report['details'].append({
                    'email': user.email, 'name': user.get_full_name(), 'role': 'user',
                    'django_status': 'Создан' if created else 'Обновлён',
                    'keycloak_status': job.get_state_display(),
                })
    except IntegrityError:
        report.update(errors=['Конфликт email/UUID при параллельном импорте. Данные файла не сохранены.'],
                      created_django=0, updated_django=0, queued=0, details=[])
        return report
    report['success'] = True
    return report
