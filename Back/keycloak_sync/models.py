from django.conf import settings
from django.db import models
from django.utils import timezone


class SyncJob(models.Model):
    class State(models.TextChoices):
        PENDING = 'pending', 'Ожидает'
        SYNCED = 'synced', 'Синхронизирован'
        FAILED = 'failed', 'Ошибка'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sync_job')
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING, db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    next_retry = models.DateTimeField(default=timezone.now, null=True, blank=True)
    last_error = models.CharField(max_length=250, blank=True)
    credentials_issued_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
