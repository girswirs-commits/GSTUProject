"""
API эндпоинты для заявок на ремонт и закупку оборудования.
"""

from django.http import JsonResponse
from .decorators import require_http_methods, require_POST

from .decorators import api_login_required, api_admin_required, parse_json_request, api_errors, text_field, positive_integer
from equipment.services import create_request, resolve_request
from equipment.models import EquipmentRequest


@require_http_methods(['GET', 'POST'])
@api_login_required
@api_errors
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
                'user_id': str(req.user_id),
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

    equipment_id = payload.get('equipment_id')
    if equipment_id is not None:
        positive_integer(equipment_id, 'equipment_id')
    req = create_request(actor=user, request_type=payload.get('request_type'), equipment_id=equipment_id,
                         requested_item_name=text_field(payload, 'requested_item_name', max_length=255),
                         description=text_field(payload, 'description', required=True))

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
@api_errors
def admin_resolve_request(request, pk):
    """
    Рассмотрение заявки администратором (смена статуса и добавление комментария).
    """
    payload, err_resp = parse_json_request(request)
    if err_resp:
        return err_resp

    req = resolve_request(pk, actor=request.user, status=text_field(payload, 'status', required=True, max_length=20),
                          comment=text_field(payload, 'admin_comment') if 'admin_comment' in payload else None)

    return JsonResponse({
        'status': 'success',
        'detail': f'Заявка #{pk} переведена в статус "{req.get_status_display()}"',
        'request_id': req.id,
        'request_status': req.status,
        'admin_comment': req.admin_comment,
        'resolved_at': req.resolved_at.isoformat()
    })
