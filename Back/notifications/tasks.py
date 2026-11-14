"""
Фоновые периодические задачи лаборатории.
Этот файл содержит функции, которые вызываются по ночам автоматически:
1. Автоотмена невостребованных броней (если человек не пришел в день начала).
2. Автоматическая блокировка студентов/преподавателей, просрочивших возврат оборудования.
"""

import logging
from django.utils import timezone
from bookings.models import Booking

logger = logging.getLogger(__name__)


def expire_no_show_bookings():
    """
    Правило 'Не явился — бронь сгорела':
    Если наступил новый день, а вчерашнее бронирование так и осталось со статусом 'active'
    (то есть человек не забрал прибор), освобождаем прибор для других,
    меняя статус на 'expired' (истекло).
    """
    today = timezone.now().date()

    # Ищем брони, у которых дата начала уже прошла, но статус всё еще активный
    expired_bookings = Booking.objects.filter(
        status='active',
        start_date__lt=today
    )

    count = expired_bookings.count()
    if count > 0:
        logger.info(f"[Автоотмена] Найдено {count} невостребованных броней. Переводим в статус 'expired'.")
        # Массово обновляем статус одной командой к базе данных
        expired_bookings.update(status='expired')
    else:
        logger.debug("[Автоотмена] Невостребованных броней на сегодня нет.")


def block_overdue_users():
    """
    Правило 'Забыл вернуть — получил бан':
    Если прибор выдан на руки (статус 'issued'), а дата окончания аренды уже вчера прошла,
    находим владельца и ставим ему блокировку в профиле, чтобы он не мог бронировать
    новые вещи, пока не разберется со старыми.
    """
    today = timezone.now().date()

    # Ищем все просроченные выданные приборы
    overdue_bookings = Booking.objects.filter(
        status='issued',
        end_date__lt=today
    ).select_related('user', 'user__profile', 'equipment')

    blocked_count = 0
    for booking in overdue_bookings:
        profile = getattr(booking.user, 'profile', None)
        # Если профиль есть и человек еще не был заблокирован — блокируем
        if profile and not profile.is_blocked:
            profile.is_blocked = True
            profile.block_reason = f"Просрочка возврата оборудования #{booking.equipment.inventory_number}"
            profile.save()
            blocked_count += 1
            logger.warning(
                f"[Автоблокировка] Пользователь {booking.user.email} заблокирован за невозврат оборудования #{booking.equipment.inventory_number}."
            )

    logger.info(f"[Автоблокировка] Проверка завершена. Заблокировано новых должников: {blocked_count}.")
