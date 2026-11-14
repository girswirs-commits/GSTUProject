from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from .client import get_keycloak_admin
from .exceptions import KeycloakSyncError
from .models import SyncJob
from .services import IdentityConflict, provision_user

MAX_ATTEMPTS = 10


def process_batch(limit=50):
    done = 0
    for _ in range(limit):
        due = Q(sync_job__state=SyncJob.State.PENDING) | Q(
            sync_job__state=SyncJob.State.FAILED, sync_job__next_retry__lte=timezone.now(),
        )
        with transaction.atomic():
            # Везде порядок lock один: User -> job/profile. CSV сначала блокирует User.
            user = get_user_model().objects.filter(due, sync_job__attempts__lt=MAX_ATTEMPTS).select_for_update(
                of=('self',), skip_locked=True,
            ).order_by('pk').first()
            if user is None:
                break
            job = SyncJob.objects.select_for_update().get(user=user)
            job.attempts += 1
            permanent = False
            try:
                with transaction.atomic():
                    provision_user(get_keycloak_admin(), user)
            except (KeycloakSyncError, ImproperlyConfigured, IntegrityError) as exc:
                permanent = isinstance(exc, (IdentityConflict, ImproperlyConfigured, IntegrityError))
                job.state = SyncJob.State.FAILED
                job.last_error = str(exc) if isinstance(exc, KeycloakSyncError) else 'Ошибка настройки или конфликт UUID. Нужна ручная сверка.'
                job.next_retry = None if permanent or job.attempts >= MAX_ATTEMPTS else timezone.now() + timedelta(seconds=min(300, 2 ** job.attempts))
            else:
                job.state, job.last_error, job.next_retry = SyncJob.State.SYNCED, '', None
            job.save()
            done += 1
    return done
