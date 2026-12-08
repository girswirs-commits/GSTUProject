"""
API эндпоинты для лаборанта/администратора кафедры:
- Журнал выдач оборудования и методичек
- Выдача приборов на руки (issue)
- Прием возврата оборудования (return)
- Блокировка и разблокировка пользователей
"""

from django.http import JsonResponse
from .decorators import require_GET, require_POST
from django.utils import timezone
from django.db.models import Q
from django.contrib.auth import get_user_model

from .decorators import (
    api_admin_required, parse_json_request, api_errors,
    text_field, choice_list, multi_values,
)
from django.core.exceptions import ValidationError
from bookings.services import transition_booking, set_blocked
from bookings.models import LoanJournal
from equipment.models import Equipment

User = get_user_model()


@require_GET
@api_admin_required
@api_errors
def admin_list_loans(request):
    """
    Журнал всех броней и выдач кафедры для лаборанта.
    Фильтры:
    - status (reserved, issued, returned, overdue, cancelled; можно несколько)
    - search (поиск по email студента, группе, наименованию оборудования или серийному номеру)
    """
    qs = LoanJournal.objects.select_related(
        'user', 'equipment', 'equipment__category', 'inventory_batch', 'inventory_batch__category'
    ).all().order_by('-created_at')

    statuses = choice_list(request, 'status', LoanJournal.STATUS_CHOICES)
    if statuses:
        qs = qs.filter(status__in=statuses)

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
@api_errors
def admin_issue_loan(request, pk):
    payload, error = parse_json_request(request)
    if error is not None:
        return error
    condition = text_field(payload, 'condition_on_issue') or 'ok'
    loan = transition_booking(pk, actor=request.user, action='issue', condition=condition)
    return JsonResponse({'status': 'success', 'detail': f'Оборудование по брони #{pk} выдано на руки',
                         'booking_id': pk, 'booking_status': loan.status,
                         'actual_issued_at': loan.actual_issued_at.isoformat()})


@require_POST
@api_admin_required
@api_errors
def admin_return_loan(request, pk):
    payload, error = parse_json_request(request)
    if error is not None:
        return error
    condition = text_field(payload, 'condition_on_return') or 'ok'
    loan = transition_booking(pk, actor=request.user, action='return', condition=condition)
    return JsonResponse({'status': 'success', 'detail': f'Возврат по брони #{pk} принят',
                         'booking_id': pk, 'booking_status': loan.status,
                         'returned_at': loan.returned_at.isoformat(), 'condition_on_return': condition})


@require_POST
@api_admin_required
@api_errors
def admin_block_user(request, user_id):
    payload, error = parse_json_request(request)
    if error is not None:
        return error
    blocked = payload.get('is_blocked', True)
    if not isinstance(blocked, bool):
        raise ValidationError('is_blocked должен быть boolean.')
    if blocked and str(request.user.pk) == str(user_id):
        raise ValidationError('Нельзя заблокировать собственную учётную запись')
    user = set_blocked(user_id, actor=request.user, is_blocked=blocked, reason=text_field(payload, 'blocked_reason'))
    return JsonResponse({'status': 'success', 'detail': 'Блокировка пользователя обновлена',
                         'user_id': str(user.pk), 'is_blocked': user.is_blocked,
                         'blocked_reason': user.blocked_reason})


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


def _event_context(e):
    details = e.details or {}
    item_name = None
    serial_num = None
    if e.loan_id:
        if e.loan.equipment_id:
            item_name = e.loan.equipment.name
            serial_num = e.loan.equipment.serial_num
        elif e.loan.inventory_batch_id:
            item_name = e.loan.inventory_batch.name
    elif e.request_id:
        item_name = e.request.title or None
        if e.request.equipment_id:
            serial_num = e.request.equipment.serial_num
    elif e.action.startswith('equipment_'):
        item_name = details.get('name')
        serial_num = details.get('serial_num')

    owners = (
        e.loan.user if e.loan_id else None,
        e.target_user if e.target_user_id else None,
        e.request.user if e.request_id else None,
        e.actor if e.actor_id else None,
    )
    group_name = next((u.group_name for u in owners if u and u.group_name), None)
    return item_name, serial_num, group_name


@require_GET
@api_admin_required
@api_errors
def admin_events(request):
    from bookings.models import AuditEvent
    events = AuditEvent.objects.select_related(
        'actor', 'target_user',
        'loan__equipment', 'loan__inventory_batch', 'loan__user',
        'request__equipment', 'request__user',
    ).order_by('-id')

    actions = multi_values(request, 'action')
    if actions:
        events = events.filter(action__in=actions)
    if request.GET.get('loan_id'):
        value = request.GET['loan_id']
        if not value.isdecimal() or int(value) > 2147483647:
            raise ValidationError('Некорректный loan_id.')
        events = events.filter(loan_id=int(value))
    search = request.GET.get('search', '').strip()
    if search:
        events = events.filter(
            Q(actor__email__icontains=search) |
            Q(action__icontains=search) |
            Q(target_user__email__icontains=search) |
            Q(actor__group_name__icontains=search) |
            Q(target_user__group_name__icontains=search) |
            Q(loan__user__email__icontains=search) |
            Q(loan__user__group_name__icontains=search) |
            Q(loan__equipment__name__icontains=search) |
            Q(loan__equipment__serial_num__icontains=search) |
            Q(loan__inventory_batch__name__icontains=search) |
            Q(request__equipment__name__icontains=search) |
            Q(request__equipment__serial_num__icontains=search) |
            Q(request__requested_item_name__icontains=search) |
            Q(request__user__group_name__icontains=search)
        )

    data = []
    for e in events:
        item_name, serial_num, group_name = _event_context(e)
        data.append({
            'id': e.pk,
            'action': e.action,
            'actor': {'id': str(e.actor_id), 'email': e.actor.email} if e.actor_id else None,
            'loan_id': e.loan_id,
            'target_user_id': str(e.target_user_id) if e.target_user_id else None,
            'target_user': {
                'id': str(e.target_user_id),
                'email': e.target_user.email,
                'first_name': e.target_user.first_name,
                'last_name': e.target_user.last_name,
            } if e.target_user else None,
            'request_id': e.request_id,
            'item_name': item_name,
            'serial_num': serial_num,
            'group_name': group_name,
            'previous_status': e.previous_status,
            'new_status': e.new_status,
            'created_at': e.created_at.isoformat(),
            'details': e.details,
        })
    return JsonResponse(data, safe=False)


@require_GET
@api_admin_required
def admin_stats(request):
    from datetime import datetime, time
    from django.db.models import Count
    today = timezone.localdate()
    start = timezone.make_aware(datetime.combine(today.replace(day=1), time.min))
    loans = LoanJournal.objects.all()
    top = loans.filter(created_at__gte=start, equipment_id__isnull=False).exclude(status='cancelled').values('equipment_id', 'equipment__name').annotate(count=Count('id')).order_by('-count', 'equipment_id')[:10]
    groups = loans.values('user__group_name').annotate(total_bookings=Count('id')).order_by('user__group_name')
    return JsonResponse({'counters': {'total_bookings': loans.count(),
                                     'active_bookings': loans.filter(status__in=['reserved', 'issued', 'overdue']).count(),
                                     'overdue_bookings': loans.filter(Q(status='overdue') | Q(status='issued', due_time__lt=timezone.now())).count(),
                                     'total_equipment': Equipment.objects.count()},
                         'top_equipment': [{'equipment_id': x['equipment_id'], 'name': x['equipment__name'], 'count': x['count']} for x in top],
                         'groups': [{'group_name': x['user__group_name'], 'total_bookings': x['total_bookings']} for x in groups],
                         'periods': {'counters': 'all_time', 'groups': 'all_time', 'top_equipment': 'current_month'},
                         'top_period_start': start.isoformat()})


@require_POST
@api_admin_required
@api_errors
def admin_import_users(request):
    from csv_import.services import import_users_from_csv
    uploaded = request.FILES.get('csv_file')
    if uploaded is None:
        raise ValidationError('Прикрепите csv_file.')
    report = import_users_from_csv(uploaded)
    return JsonResponse(report, status=200 if report['success'] else 400)


@require_GET
@api_admin_required
def admin_sync_jobs(request):
    from keycloak_sync.models import SyncJob
    jobs = SyncJob.objects.select_related('user').order_by('-updated_at')[:100]
    return JsonResponse([{'id': j.pk, 'user': {'id': str(j.user_id), 'email': j.user.email},
                          'state': j.state, 'attempts': j.attempts, 'last_error': j.last_error,
                          'next_retry': j.next_retry.isoformat() if j.next_retry else None,
                          'updated_at': j.updated_at.isoformat()} for j in jobs], safe=False)
