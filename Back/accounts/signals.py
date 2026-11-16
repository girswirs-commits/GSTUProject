"""
Сигналы Django для аккаунтов пользователей app.users.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def on_user_saved(sender, instance, created, **kwargs):
    pass
