"""
API эндпоинты каталога оборудования, категорий и партий методичек.
"""

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.db.models import Q
from django.utils import timezone
from equipment.models import Category, Equipment, InventoryBatch
from bookings.models import LoanJournal


@require_GET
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
def list_equipment(request):
    """
    Каталог штучного оборудования с фильтрацией по категории, статусу и поиску.
    Query-параметры:
    - category_id (int)
    - status (available, reserved, issued, repair, blacklist)
    - search (поиск по наименованию и инвентарному номеру)
    """
    qs = Equipment.objects.select_related('category').all()

    category_id = request.GET.get('category_id')
    if category_id:
        qs = qs.filter(category_id=category_id)

    status = request.GET.get('status')
    if status:
        qs = qs.filter(status=status)

    search = request.GET.get('search', '').strip()
    if search:
        qs = qs.filter(
            Q(name__icontains=search) | Q(serial_num__icontains=search)
        )

    data = [
        {
            'id': eq.id,
            'name': eq.name,
            'serial_num': eq.serial_num,
            'category_id': eq.category_id,
            'category_name': eq.category.name if eq.category else '',
            'status': eq.status,
            'status_display': eq.get_status_display(),
            'condition': eq.condition,
            'condition_display': eq.get_condition_display(),
            'is_available': eq.is_available,
            'created_at': eq.created_at.isoformat() if eq.created_at else None,
        }
        for eq in qs
    ]
    return JsonResponse(data, safe=False)


@require_GET
def detail_equipment(request, pk):
    """
    Детальная информация о единице оборудования и занятые интервалы броней.
    """
    try:
        eq = Equipment.objects.select_related('category').get(pk=pk)
    except Equipment.DoesNotExist:
        return JsonResponse({'error': 'Not Found', 'detail': f'Оборудование #{pk} не найдено'}, status=404)

    # Достаем все активные и будущие интервалы брони для календаря
    now = timezone.now()
    active_loans = LoanJournal.objects.filter(
        equipment=eq,
        status__in=['reserved', 'issued', 'overdue'],
        due_time__gte=now
    ).order_by('start_time')

    intervals = [
        {
            'start_time': loan.start_time.isoformat(),
            'due_time': loan.due_time.isoformat(),
            'status': loan.status,
        }
        for loan in active_loans
    ]

    data = {
        'id': eq.id,
        'name': eq.name,
        'serial_num': eq.serial_num,
        'category': {
            'id': eq.category_id,
            'name': eq.category.name if eq.category else '',
        },
        'status': eq.status,
        'status_display': eq.get_status_display(),
        'condition': eq.condition,
        'condition_display': eq.get_condition_display(),
        'is_available': eq.is_available,
        'reserved_intervals': intervals,
        'created_at': eq.created_at.isoformat() if eq.created_at else None,
    }
    return JsonResponse(data)


@require_GET
def list_batches(request):
    """
    Каталог партий методических руководств и расходных материалов без серийных номеров.
    """
    qs = InventoryBatch.objects.select_related('category').all()

    category_id = request.GET.get('category_id')
    if category_id:
        qs = qs.filter(category_id=category_id)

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
