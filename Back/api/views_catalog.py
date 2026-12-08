"""
API эндпоинты каталога оборудования, категорий и партий методичек.
"""

from django.http import JsonResponse
from django.db.models import Q
from django.utils import timezone
from equipment.models import Category, Equipment, InventoryBatch
from .decorators import require_GET, api_errors, int_list, choice_list


STATUS_LABELS = dict(Equipment.STATUS_CHOICES)


def media_data(eq):
    from equipment_media.services import catalog_media
    return catalog_media(eq)


def _effective_status(eq):
    return eq.technical_status if eq.technical_status != 'available' else eq.occupancy


def _reserved_intervals(eq, now):
    loans = [
        loan for loan in eq.loans.all()
        if loan.status in ('issued', 'overdue') or (loan.status == 'reserved' and loan.due_time >= now)
    ]
    loans.sort(key=lambda loan: loan.start_time)
    return [
        {
            'start_time': loan.start_time.isoformat(),
            'due_time': loan.due_time.isoformat(),
            'status': loan.status,
        }
        for loan in loans
    ]


def _instance_data(eq, now):
    effective = _effective_status(eq)
    return {
        'id': eq.id,
        'serial_num': eq.serial_num,
        'status': effective,
        'technical_status': eq.technical_status,
        'occupancy': eq.occupancy,
        'condition': eq.condition,
        'condition_display': eq.get_condition_display(),
        'is_available': eq.is_available,
        'reserved_intervals': _reserved_intervals(eq, now),
    }


@require_GET
@api_errors
def list_categories(request):
    """
    Список категорий фонда кафедры.
    """
    categories = Category.objects.all().order_by('name')
    data = [
        {
            'id': cat.id,
            'name': cat.name,
            'created_at': cat.created_at.isoformat() if cat.created_at else None,
        }
        for cat in categories
    ]
    return JsonResponse(data, safe=False)


@require_GET
@api_errors
def list_equipment(request):
    """
    Каталог штучного оборудования с фильтрацией по категории, статусу и поиску.
    Query-параметры:
    - category_id (int, можно несколько: ?category_id=1&category_id=2 или ?category_id=1,2)
    - status (available, reserved, issued, repair, blacklist; можно несколько)
    - search (поиск по наименованию и инвентарному номеру)
    - group (1/true — группировать одинаковые модели по (category_id, name))
    """
    qs = Equipment.objects.select_related('category').prefetch_related('loans').all()

    category_ids = int_list(request, 'category_id')
    if category_ids:
        qs = qs.filter(category_id__in=category_ids)

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(serial_num__icontains=search))

    statuses = choice_list(request, 'status', Equipment.STATUS_CHOICES)
    items = list(qs)
    if statuses:
        allowed_statuses = set(statuses)
        items = [eq for eq in items if _effective_status(eq) in allowed_statuses]

    group_counts = {}
    if items:
        names = {eq.name for eq in items}
        cat_ids = {eq.category_id for eq in items}
        all_group_items = Equipment.objects.filter(
            category_id__in=cat_ids, name__in=names
        ).prefetch_related('loans')
        for item in all_group_items:
            key = (item.category_id, item.name)
            total, available = group_counts.get(key, (0, 0))
            group_counts[key] = (total + 1, available + (1 if item.is_available else 0))

    if request.GET.get('group', '').strip().lower() in ('1', 'true'):
        grouped = {}
        for eq in items:
            grouped.setdefault((eq.category_id, eq.name), []).append(eq)
        selected = []
        for group_items in grouped.values():
            group_items.sort(key=lambda eq: eq.serial_num)
            rep = next((eq for eq in group_items if eq.is_available), group_items[0])
            selected.append(rep)
        items = selected

    data = []
    for eq in items:
        effective = _effective_status(eq)
        total_cnt, avail_cnt = group_counts.get((eq.category_id, eq.name), (1, 1 if eq.is_available else 0))
        data.append({
            'id': eq.id,
            'name': eq.name,
            'serial_num': eq.serial_num,
            'category_id': eq.category_id,
            'category_name': eq.category.name if eq.category else '',
            'status': effective,
            'technical_status': eq.technical_status,
            'occupancy': eq.occupancy,
            **media_data(eq),
            'status_display': STATUS_LABELS[effective],
            'condition': eq.condition,
            'condition_display': eq.get_condition_display(),
            'is_available': eq.is_available,
            'instances_count': total_cnt,
            'available_instances_count': avail_cnt,
            'created_at': eq.created_at.isoformat() if eq.created_at else None,
        })
    return JsonResponse(data, safe=False)


@require_GET
@api_errors
def detail_equipment(request, pk):
    """
    Детальная информация о единице оборудования, её экземплярах и занятых интервалах броней.
    """
    try:
        eq = Equipment.objects.select_related('category').prefetch_related('loans').get(pk=pk)
    except Equipment.DoesNotExist:
        return JsonResponse({'error': 'Not Found', 'detail': f'Оборудование #{pk} не найдено'}, status=404)

    now = timezone.now()
    same_model = Equipment.objects.filter(
        category_id=eq.category_id, name=eq.name
    ).prefetch_related('loans').order_by('serial_num')
    instances = [_instance_data(item, now) for item in same_model]
    effective = _effective_status(eq)

    data = {
        'id': eq.id,
        'name': eq.name,
        'serial_num': eq.serial_num,
        'category': {
            'id': eq.category_id,
            'name': eq.category.name if eq.category else '',
        },
        'status': effective,
        'technical_status': eq.technical_status,
        'occupancy': eq.occupancy,
        **media_data(eq),
        'status_display': STATUS_LABELS[effective],
        'condition': eq.condition,
        'condition_display': eq.get_condition_display(),
        'is_available': eq.is_available,
        'reserved_intervals': _reserved_intervals(eq, now),
        'instances': instances,
        'instances_count': len(instances),
        'available_instances_count': sum(1 for item in instances if item['is_available']),
        'created_at': eq.created_at.isoformat() if eq.created_at else None,
    }
    return JsonResponse(data)


@require_GET
@api_errors
def list_batches(request):
    """
    Каталог партий методических руководств и расходных материалов без серийных номеров.
    """
    qs = InventoryBatch.objects.select_related('category').all()

    category_ids = int_list(request, 'category_id')
    if category_ids:
        qs = qs.filter(category_id__in=category_ids)

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(name__icontains=search)

    data = [
        {
            'id': batch.id,
            'name': batch.name,
            'category_id': batch.category_id,
            'category_name': batch.category.name if batch.category else '',
            'total_quantity': batch.total_quantity,
            'available_quantity': batch.available_quantity,
            'created_at': batch.created_at.isoformat() if batch.created_at else None,
        }
        for batch in qs
    ]
    return JsonResponse(data, safe=False)
