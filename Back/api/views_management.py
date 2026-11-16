"""
API эндпоинты для лаборанта/администратора кафедры:
- Журнал выдач оборудования и методичек
- Выдача приборов на руки (issue)
- Прием возврата оборудования (return)
- Блокировка и разблокировка пользователей
"""

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from django.utils import timezone
from django.db import transaction
from django.db.models import Q
from django.contrib.auth import get_user_model

from .decorators import api_admin_required, parse_json_request
from bookings.models import LoanJournal
from equipment.models import Equipment

User = get_user_model()


@require_GET
@api_admin_required
def admin_list_loans(request):
    """
    Журнал всех броней и выдач кафедры для лаборанта.
    Фильтры:
    - status (reserved, issued, returned, overdue, cancelled)
    - search (поиск по email студента, группе, наименованию оборудования или серийному номеру)
    """
    qs = LoanJournal.objects.select_related(
        'user', 'equipment', 'equipment__category', 'inventory_batch', 'inventory_batch__category'
    ).all().order_by('-created_at')

    status_filter = request.GET.get('status')
    if status_filter:
        qs = qs.filter(status=status_filter)

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(
            Q(user__email__icontains=search) |
            Q(user__group_name__icontains=search) |
            Q(equipment__name__icontains=search) |
            Q(equipment__serial_num__icontains=search) |
            Q(inventory_batch__name__icontains=search)
        )

    data = []
    for loan in qs:
        item_title = loan.equipment.name if loan.equipment else (loan.inventory_batch.name if loan.inventory_batch else 'Предмет')
        serial_num = loan.equipment.serial_num if loan.equipment else None
        data.append({
            'id': loan.id,
            'user': {
                'id': str(loan.user.id),
                'email': loan.user.email,
                'group_name': loan.user.group_name,
                'role': loan.user.role,
                'is_blocked': loan.user.is_blocked,
            },
            'item_type': 'equipment' if loan.equipment else 'inventory_batch',
            'item_id': loan.equipment_id if loan.equipment else loan.inventory_batch_id,
            'item_name': item_title,
            'serial_num': serial_num,
            'quantity': loan.quantity,
            'start_time': loan.start_time.isoformat() if loan.start_time else None,
            'due_time': loan.due_time.isoformat() if loan.due_time else None,
            'actual_issued_at': loan.actual_issued_at.isoformat() if loan.actual_issued_at else None,
            'returned_at': loan.returned_at.isoformat() if loan.returned_at else None,
            'status': loan.status,
            'status_display': loan.get_status_display(),
            'condition_on_issue': loan.condition_on_issue,
            'condition_on_return': loan.condition_on_return,
            'created_at': loan.created_at.isoformat() if loan.created_at else None,
        })
    return JsonResponse(data, safe=False)


@require_POST
@api_admin_required
def admin_issue_loan(request, pk):
    """
    Отметка о выдаче прибора на руки (статус 'issued').
    """
    payload, _ = parse_json_request(request)
    condition_on_issue = payload.get('condition_on_issue', 'ok') if payload else 'ok'

    with transaction.atomic():
        try:
            loan = LoanJournal.objects.select_for_update().get(pk=pk)
        except LoanJournal.DoesNotExist:
            return JsonResponse({'error': 'Not Found', 'detail': f'Бронь #{pk} не найдена'}, status=404)

        if loan.status != 'reserved':
            return JsonResponse({
                'error': 'Bad Request',
                'detail': f'Выдать можно только ожидающую бронь (текущий статус: {loan.get_status_display()})'
            }, status=400)

        now = timezone.now()
        loan.status = 'issued'
        loan.actual_issued_at = now
        loan.condition_on_issue = condition_on_issue
        loan.save(update_fields=['status', 'actual_issued_at', 'condition_on_issue'])

        # Если это штучный прибор — переводим статус оборудования в 'issued'
        if loan.equipment:
            loan.equipment.status = 'issued'
            loan.equipment.save(update_fields=['status'])

    return JsonResponse({
        'status': 'success',
        'detail': f'Оборудование по брони #{pk} успешно выдано на руки',
        'booking_id': pk,
        'booking_status': 'issued',
        'actual_issued_at': now.isoformat()
    })


@require_POST
@api_admin_required
def admin_return_loan(request, pk):
    """
    Приём возврата оборудования от студента (статус 'returned').
    Принимает condition_on_return ('ok', 'damaged_case', 'broken', 'lost').
    """
    payload, _ = parse_json_request(request)
    condition_on_return = payload.get('condition_on_return', 'ok') if payload else 'ok'

    with transaction.atomic():
        try:
            loan = LoanJournal.objects.select_for_update().get(pk=pk)
        except LoanJournal.DoesNotExist:
            return JsonResponse({'error': 'Not Found', 'detail': f'Бронь #{pk} не найдена'}, status=404)

        if loan.status not in ['issued', 'overdue']:
            return JsonResponse({
                'error': 'Bad Request',
                'detail': f'Принять возврат можно только для выданных или просроченных приборов (текущий статус: {loan.get_status_display()})'
            }, status=400)

        now = timezone.now()
        loan.status = 'returned'
        loan.returned_at = now
        loan.condition_on_return = condition_on_return
        loan.save(update_fields=['status', 'returned_at', 'condition_on_return'])

        # Если это штучный прибор
        if loan.equipment:
            eq = loan.equipment
            eq.condition = condition_on_return
            if condition_on_return in ['damaged_case', 'broken']:
                eq.status = 'repair'
            elif condition_on_return == 'lost':
                eq.status = 'blacklist'
            else:
                eq.status = 'available'
            eq.save(update_fields=['status', 'condition'])

        # Если это партия методичек — возвращаем количество
        if loan.inventory_batch:
            loan.inventory_batch.available_quantity += loan.quantity
            loan.inventory_batch.save(update_fields=['available_quantity'])

    return JsonResponse({
        'status': 'success',
        'detail': f'Возврат по брони #{pk} успешно принят',
        'booking_id': pk,
        'booking_status': 'returned',
        'returned_at': now.isoformat(),
        'condition_on_return': condition_on_return
    })


@require_POST
@api_admin_required
def admin_block_user(request, user_id):
    """
    Блокировка или разблокировка пользователя лаборантом.
    Body:
    - is_blocked (bool, default true)
    - blocked_reason (str)
    """
    payload, err_resp = parse_json_request(request)
    if err_resp:
        return err_resp

    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        return JsonResponse({'error': 'Not Found', 'detail': f'Пользователь {user_id} не найден'}, status=404)

    is_blocked = bool(payload.get('is_blocked', True))
    blocked_reason = payload.get('blocked_reason')

    user.is_blocked = is_blocked
    user.blocked_reason = blocked_reason if is_blocked else None
    user.blocked_at = timezone.now() if is_blocked else None
    user.save(update_fields=['is_blocked', 'blocked_reason', 'blocked_at'])

    action_label = "заблокирован" if is_blocked else "разблокирован"
    return JsonResponse({
        'status': 'success',
        'detail': f'Пользователь {user.email} успешно {action_label}',
        'user_id': str(user.id),
        'is_blocked': user.is_blocked,
        'blocked_reason': user.blocked_reason
    })


@require_GET
@api_admin_required
def admin_list_users(request):
    """
    Список пользователей кафедры с фильтрацией по статусу блокировки и группе.
    """
    qs = User.objects.all().order_by('email')

    is_blocked = request.GET.get('is_blocked')
    if is_blocked is not None:
        qs = qs.filter(is_blocked=(is_blocked.lower() in ['true', '1']))

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(
            Q(email__icontains=search) | Q(group_name__icontains=search)
        )

    data = [
        {
            'id': str(u.id),
            'email': u.email,
            'role': u.role,
            'group_name': u.group_name,
            'is_blocked': u.is_blocked,
            'blocked_reason': u.blocked_reason,
            'blocked_at': u.blocked_at.isoformat() if u.blocked_at else None,
            'created_at': u.created_at.isoformat() if getattr(u, 'created_at', None) else None,
        }
        for u in qs
    ]
    return JsonResponse(data, safe=False)
