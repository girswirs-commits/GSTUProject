"""
Сигналы Django для автоматического создания профиля пользователя.
Когда в базе появляется новый User, сигнал автоматически создает для него UserProfile.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
from .models import UserProfile


# Ловим событие сохранения модели пользователя (User)
@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_or_update_user_profile(sender, instance, created, **kwargs):
    if kwargs.get('raw'):
        return
    # Если юзер только что создан в базе — сразу создаем ему профиль
    if created:
        UserProfile.objects.get_or_create(user=instance)
    else:
        # Если юзер просто обновился — сохраняем и его профиль
        if hasattr(instance, 'profile'):
            instance.profile.save()
