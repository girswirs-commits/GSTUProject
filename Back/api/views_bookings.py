"""
API эндпоинты для бронирования оборудования и методичек пользователями.
"""

from datetime import datetime, time
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.db.models import Q
from django.utils import timezone

from .decorators import (
    require_http_methods, require_POST, api_login_required,
    parse_json_request, api_errors, positive_integer, choice_list,
)
from bookings.services import create_booking, transition_booking
from bookings.models import LoanJournal


def _blocked_payload(user):
    now = timezone.now()
    today = timezone.localdate(now)
    overdue_qs = LoanJournal.objects.filter(
        Q(status='overdue') | Q(status='issued', due_time__lt=now),
        user=user,
    ).select_related('equipment', 'inventory_batch').order_by('due_time')
    overdue_loans = []
    for loan in overdue_qs:
        item_name = loan.equipment.name if loan.equipment else (loan.inventory_batch.name if loan.inventory_batch else 'Предмет')
        due_date = timezone.localtime(loan.due_time).date()
        overdue_loans.append({
            'booking_id': loan.id,
            'item_name': item_name,
            'serial_num': loan.equipment.serial_num if loan.equipment else None,
            'quantity': loan.quantity,
            'due_time': loan.due_time.isoformat(),
            'overdue_days': max(1, (today - due_date).days),
        })
    return {
        'error': 'Bad Request',
        'code': 'USER_BLOCKED',
        'detail': 'Пользователь заблокирован. Создание новых бронирований запрещено.',
        'blocked_reason': user.blocked_reason,
        'blocked_at': user.blocked_at.isoformat() if user.blocked_at else None,
        'overdue_loans': overdue_loans,
    }


def _parse_datetime(dt_str, is_end=False):
    """
    Парсит строку даты или даты-времени в aware datetime.
    Поддерживает форматы 'YYYY-MM-DD' и 'YYYY-MM-DDTHH:MM[:SS]...'.
    """
    if not isinstance(dt_str, str) or not dt_str:
        return None
    dt_str = str(dt_str).strip()
    tz = timezone.get_current_timezone()

    if len(dt_str) == 10:
        try:
            d = datetime.strptime(dt_str, "%Y-%m-%d").date()
            return timezone.make_aware(datetime.combine(d, time(18) if is_end else time(9)), tz)
        except ValueError:
            return None

    # Попытка парсинга полной даты-времени
    try:
        dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
        if timezone.is_naive(dt):
            return timezone.make_aware(dt, tz)
        return dt
    except ValueError:
        return None

@require_http_methods(['GET', 'POST'])
@api_login_required
@api_errors
def bookings_collection(request):
    """
    GET: Список бронирований текущего пользователя.
    POST: Создание новой брони (штучное оборудование или методичка).
    """
    if request.method == 'GET':
        qs = LoanJournal.objects.filter(user=request.user).select_related(
            'equipment', 'equipment__category', 'inventory_batch', 'inventory_batch__category'
        ).order_by('-created_at')

        statuses = choice_list(request, 'status', LoanJournal.STATUS_CHOICES)
        if statuses:
            qs = qs.filter(status__in=statuses)

        data = []
        for loan in qs:
            item_type = 'equipment' if loan.equipment_id else 'inventory_batch'
            item_name = loan.equipment.name if loan.equipment else (loan.inventory_batch.name if loan.inventory_batch else 'Удаленный предмет')
            serial_num = loan.equipment.serial_num if loan.equipment else None
            data.append({
                'id': loan.id,
                'item_type': item_type,
                'item_name': item_name,
                'serial_num': serial_num,
                'quantity': loan.quantity,
                'start_time': loan.start_time.isoformat() if loan.start_time else None,
                'due_time': loan.due_time.isoformat() if loan.due_time else None,
                'actual_issued_at': loan.actual_issued_at.isoformat() if loan.actual_issued_at else None,
                'returned_at': loan.returned_at.isoformat() if loan.returned_at else None,
                'status': loan.status,
                'status_display': loan.get_status_display(),
                'created_at': loan.created_at.isoformat() if loan.created_at else None,
            })
        return JsonResponse(data, safe=False)

    # POST: Создание бронирования
    payload, err_resp = parse_json_request(request)
    if err_resp:
        return err_resp

    user = get_user_model().objects.get(pk=request.user.pk)
    if user.is_blocked:
        return JsonResponse(_blocked_payload(user), status=400)

    equipment_id = payload.get('equipment_id')
    batch_id = payload.get('inventory_batch_id')
    quantity = positive_integer(payload.get('quantity', 1), 'quantity')
    for name in ('equipment_id', 'inventory_batch_id'):
        if payload.get(name) is not None:
            positive_integer(payload[name], name)
    start_time_raw = payload.get('start_time')
    due_time_raw = payload.get('due_time')

    start_time = _parse_datetime(start_time_raw, is_end=False)
    due_time = _parse_datetime(due_time_raw, is_end=True)

    if not start_time or not due_time:
        return JsonResponse({
            'error': 'Bad Request',
            'detail': 'Необходимо указать корректные даты start_time и due_time (в формате YYYY-MM-DD или ISO)'
        }, status=400)

    loan = create_booking(actor=request.user, equipment_id=equipment_id, inventory_batch_id=batch_id,
                          quantity=quantity, start_time=start_time, due_time=due_time)
    title = loan.equipment.name if loan.equipment else loan.inventory_batch.name
    return JsonResponse({'status': 'success', 'detail': f'Успешно забронировано: {title}',
                         'booking': {'id': loan.id, 'item_name': title, 'quantity': loan.quantity,
                                     'start_time': loan.start_time.isoformat(), 'due_time': loan.due_time.isoformat(),
                                     'booking_status': loan.status}}, status=201)


@require_POST
@api_login_required
@api_errors
def cancel_booking(request, pk):
    """
    Отмена бронирования пользователем (до момента выдачи).
    """
    loan = transition_booking(pk, actor=request.user, action='cancel')
    return JsonResponse({'status': 'success', 'detail': f'Бронирование #{pk} отменено',
                         'booking_id': pk, 'booking_status': loan.status})
