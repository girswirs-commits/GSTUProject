"""
API эндпоинты для заявок на ремонт и закупку оборудования.
"""

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.utils import timezone

from .decorators import api_login_required, api_admin_required, parse_json_request
from equipment.models import EquipmentRequest, Equipment


@require_http_methods(['GET', 'POST'])
@api_login_required
def requests_collection(request):
    """
    GET: Список заявок (студент видит свои, администратор - все).
    POST: Создание новой заявки на ремонт или закупку.
    """
    user = request.user
    is_admin = (getattr(user, 'role', '') == 'admin')

    if request.method == 'GET':
        qs = EquipmentRequest.objects.select_related('user', 'equipment', 'resolved_by').all().order_by('-created_at')
        if not is_admin:
            qs = qs.filter(user=user)

        status_filter = request.GET.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)

        type_filter = request.GET.get('request_type')
        if type_filter:
            qs = qs.filter(request_type=type_filter)

        data = []
        for req in qs:
            data.append({
                'id': req.id,
                'request_type': req.request_type,
                'request_type_display': req.get_request_type_display(),
                'equipment_id': req.equipment_id,
                'equipment_name': req.equipment.name if req.equipment else None,
                'equipment_serial': req.equipment.serial_num if req.equipment else None,
                'requested_item_name': req.requested_item_name,
                'title': req.title,
                'user_email': req.user.email,
                'user_group': req.user.group_name,
                'description': req.description,
                'status': req.status,
                'status_display': req.get_status_display(),
                'admin_comment': req.admin_comment,
                'resolved_by': req.resolved_by.email if req.resolved_by else None,
                'created_at': req.created_at.isoformat() if req.created_at else None,
                'resolved_at': req.resolved_at.isoformat() if req.resolved_at else None,
            })
        return JsonResponse(data, safe=False)

    # POST: Создание заявки
    payload, err_resp = parse_json_request(request)
    if err_resp:
        return err_resp

    req_type = payload.get('request_type')
    equipment_id = payload.get('equipment_id')
    requested_item_name = payload.get('requested_item_name')
    description = payload.get('description', '').strip()

    if req_type not in ['repair', 'new']:
        return JsonResponse({
            'error': 'Bad Request',
            'detail': 'Тип заявки (request_type) должен быть "repair" или "new"'
        }, status=400)

    if not description:
        return JsonResponse({
            'error': 'Bad Request',
            'detail': 'Поле description обязательно для заполнения'
        }, status=400)

    equipment = None
    if req_type == 'repair':
        if not equipment_id:
            return JsonResponse({
                'error': 'Bad Request',
                'detail': 'Для заявки на ремонт необходимо указать equipment_id'
            }, status=400)
        try:
            equipment = Equipment.objects.get(pk=equipment_id)
        except Equipment.DoesNotExist:
            return JsonResponse({'error': 'Not Found', 'detail': 'Выбранное оборудование не найдено'}, status=404)
        requested_item_name = None

    elif req_type == 'new':
        if not requested_item_name or not requested_item_name.strip():
            return JsonResponse({
                'error': 'Bad Request',
                'detail': 'Для закупки нового оборудования необходимо указать requested_item_name'
            }, status=400)
        requested_item_name = requested_item_name.strip()
        equipment = None

    req = EquipmentRequest.objects.create(
        request_type=req_type,
        equipment=equipment,
        requested_item_name=requested_item_name,
        user=user,
        description=description,
        status='pending'
    )

    return JsonResponse({
        'status': 'success',
        'detail': 'Заявка успешно зарегистрирована',
        'request': {
            'id': req.id,
            'request_type': req.request_type,
            'title': req.title,
            'status': req.status,
            'created_at': req.created_at.isoformat(),
        }
    }, status=201)


@require_POST
@api_admin_required
def admin_resolve_request(request, pk):
    """
    Рассмотрение заявки администратором (смена статуса и добавление комментария).
    """
    payload, err_resp = parse_json_request(request)
    if err_resp:
        return err_resp

    try:
        req = EquipmentRequest.objects.get(pk=pk)
    except EquipmentRequest.DoesNotExist:
        return JsonResponse({'error': 'Not Found', 'detail': f'Заявка #{pk} не найдена'}, status=404)

    new_status = payload.get('status')
    valid_statuses = ['approved', 'in_progress', 'completed', 'failed', 'rejected']
    if new_status not in valid_statuses:
        return JsonResponse({
            'error': 'Bad Request',
            'detail': f'Недопустимый статус. Возможные варианты: {", ".join(valid_statuses)}'
        }, status=400)

    admin_comment = payload.get('admin_comment')

    req.status = new_status
    if admin_comment is not None:
        req.admin_comment = admin_comment
    req.resolved_by = request.user
    req.resolved_at = timezone.now()
    req.save(update_fields=['status', 'admin_comment', 'resolved_by', 'resolved_at'])
    req.sync_equipment_status()

    return JsonResponse({
        'status': 'success',
        'detail': f'Заявка #{pk} переведена в статус "{req.get_status_display()}"',
        'request_id': req.id,
        'request_status': req.status,
        'admin_comment': req.admin_comment,
        'resolved_at': req.resolved_at.isoformat()
    })
