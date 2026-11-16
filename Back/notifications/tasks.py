"""
Фоновые периодические задачи лаборатории.
1. Автоотмена невостребованных броней (если пользователь не забрал оборудование в день начала).
2. Автоматическая блокировка пользователей, просрочивших возврат оборудования (due_time < NOW).
"""

import logging
from django.utils import timezone
from bookings.models import LoanJournal

logger = logging.getLogger(__name__)


def expire_no_show_bookings():
    """
    Автоотмена невостребованных броней:
    Если наступил новый день, а бронь осталась со статусом 'reserved',
    освобождаем оборудование для других, меняя статус на 'cancelled'.
    """
    today = timezone.now().date()

    expired_loans = LoanJournal.objects.filter(
        status='reserved',
        start_time__date__lt=today
    )

    count = expired_loans.count()
    if count > 0:
        logger.info(f"[Автоотмена] Найдено {count} невостребованных броней. Переводим в статус 'cancelled'.")
        eq_ids = list(expired_loans.values_list('equipment_id', flat=True))
        expired_loans.update(status='cancelled')
        from equipment.models import Equipment
        for eq_id in set(filter(None, eq_ids)):
            has_other = LoanJournal.objects.filter(
                equipment_id=eq_id,
                status__in=['reserved', 'issued', 'overdue']
            ).exists()
            if not has_other:
                Equipment.objects.filter(pk=eq_id).update(status='available')
    else:
        logger.debug("[Автоотмена] Невостребованных броней нет.")


def block_overdue_users():
    """
    Автоматическая блокировка должников:
    Если прибор выдан на руки (status='issued'), а срок сдачи (due_time) уже прошёл,
    переводим статус записи в 'overdue' и блокируем пользователя в app.users.
    """
    now = timezone.now()

    overdue_loans = LoanJournal.objects.filter(
        status='issued',
        due_time__lt=now
    ).select_related('user', 'equipment', 'inventory_batch')

    blocked_count = 0
    for loan in overdue_loans:
        # Переводим статус выдачи в 'overdue'
        loan.status = 'overdue'
        loan.save(update_fields=['status'])

        # При просрочке возврата прибор переводится в состояние "Утеряно" / "Недоступно" в каталоге
        if loan.equipment:
            loan.equipment.condition = 'lost'
            loan.equipment.status = 'blacklist'
            loan.equipment.save(update_fields=['condition', 'status'])

        user = loan.user
        if not user.is_blocked:
            item_desc = f"#{loan.equipment.serial_num}" if loan.equipment else f"'{loan.inventory_batch.name}'"
            user.is_blocked = True
            user.blocked_reason = f"Просрочка возврата оборудования {item_desc} (срок был: {loan.due_time.strftime('%d.%m.%Y %H:%M')})"
            user.blocked_at = now
            user.save(update_fields=['is_blocked', 'blocked_reason', 'blocked_at'])
            blocked_count += 1
            logger.warning(
                f"[Автоблокировка] Пользователь {user.email} заблокирован за просрочку возврата {item_desc}."
            )

    # Для уже существующих записей со статусом overdue также синхронизируем состояние оборудования
    existing_overdue = LoanJournal.objects.filter(status='overdue').select_related('equipment')
    for loan in existing_overdue:
        if loan.equipment and (loan.equipment.condition != 'lost' or loan.equipment.status != 'blacklist'):
            loan.equipment.condition = 'lost'
            loan.equipment.status = 'blacklist'
            loan.equipment.save(update_fields=['condition', 'status'])

    logger.info(f"[Автоблокировка] Проверка завершена. Заблокировано новых должников: {blocked_count}.")
