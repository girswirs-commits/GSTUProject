from datetime import timedelta
from django.utils import timezone
from bookings.models import Booking

def check_no_show_bookings():
    """Отмена брони при неявке в течение 2 часов"""
    now = timezone.now()
    two_hours_ago = now - timedelta(hours=2)

    expired_bookings = Booking.objects.filter(
        status='active',
        start_date__lte=now.date(),
        created_at__lte=two_hours_ago
    )

    for booking in expired_bookings:
        booking.status = 'expired'
        booking.save()
        if booking.equipment.is_manual:
            booking.equipment.available_quantity += 1
            booking.equipment.save()

def check_overdue_and_autoblock():
    """Автоблокировка пользователя за просрочку возврата > 3 дней"""
    today = timezone.now().date()
    three_days_ago = today - timedelta(days=3)

    overdue_bookings = Booking.objects.filter(
        status='issued',
        end_date__lt=three_days_ago
    )

    for booking in overdue_bookings:
        profile = getattr(booking.user, 'profile', None)
        if profile and not profile.is_blocked:
            profile.is_blocked = True
            profile.block_reason = f"Автоблокировка: просрочка возврата ({booking.equipment.name}) более чем на 3 дня."
            profile.save()