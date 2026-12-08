"""
Административные API эндпоинты для добавления, редактирования и удаления оборудования.
"""

from django.core.exceptions import ValidationError
from django.http import JsonResponse

from equipment.models import Equipment
from equipment.services import create_equipment, delete_equipment, update_equipment
from .decorators import (
    api_admin_required,
    api_errors,
    parse_json_request,
    positive_integer,
    require_http_methods,
    text_field,
)

ALLOWED_EQUIPMENT_KEYS = {'name', 'serial_num', 'category_id', 'status', 'condition'}
ALLOWED_ADMIN_STATUSES = {'available', 'repair', 'blacklist'}
ALLOWED_CONDITIONS = set(dict(Equipment.CONDITION_CHOICES))


def _serialize_equipment(eq):
    return {
        'id': eq.id,
        'name': eq.name,
        'serial_num': eq.serial_num,
        'category_id': eq.category_id,
        'category_name': eq.category.name if eq.category else '',
        'status': eq.status,
        'condition': eq.condition,
        'created_at': eq.created_at.isoformat() if eq.created_at else None,
    }


def _validate_equipment_payload(payload, partial=False):
    unknown = sorted(set(payload.keys()) - ALLOWED_EQUIPMENT_KEYS)
    if unknown:
        raise ValidationError(f'Неизвестные поля: {", ".join(unknown)}.')
    if partial and not payload:
        raise ValidationError('Укажите хотя бы одно поле для обновления.')

    fields = {}
    if not partial or 'name' in payload:
        fields['name'] = text_field(payload, 'name', required=True, max_length=255)
    if not partial or 'serial_num' in payload:
        fields['serial_num'] = text_field(payload, 'serial_num', required=True, max_length=255)
    if not partial or 'category_id' in payload:
        fields['category_id'] = positive_integer(payload.get('category_id'), 'category_id')

    if 'status' in payload:
        status = text_field(payload, 'status', required=True, max_length=20)
        if status not in ALLOWED_ADMIN_STATUSES:
            raise ValidationError('status может быть только available, repair или blacklist.')
        fields['status'] = status
    elif not partial:
        fields['status'] = 'available'

    if 'condition' in payload:
        condition = text_field(payload, 'condition', required=True, max_length=20)
        if condition not in ALLOWED_CONDITIONS:
            raise ValidationError('Недопустимое состояние прибора (condition).')
        fields['condition'] = condition
    elif not partial:
        fields['condition'] = 'ok'

    return fields


@require_http_methods(['POST'])
@api_admin_required
@api_errors
def equipment_create(request):
    payload, err_resp = parse_json_request(request)
    if err_resp is not None:
        return err_resp
    fields = _validate_equipment_payload(payload, partial=False)
    eq = create_equipment(actor=request.user, **fields)
    return JsonResponse(
        {
            'status': 'success',
            'detail': 'Оборудование добавлено',
            'equipment': _serialize_equipment(eq),
        },
        status=201,
    )


@require_http_methods(['PATCH', 'PUT', 'DELETE'])
@api_admin_required
@api_errors
def equipment_item(request, pk):
    if request.method == 'DELETE':
        delete_equipment(pk, actor=request.user)
        return JsonResponse(
            {
                'status': 'success',
                'detail': f'Оборудование #{pk} удалено',
                'equipment_id': pk,
            }
        )

    payload, err_resp = parse_json_request(request)
    if err_resp is not None:
        return err_resp
    fields = _validate_equipment_payload(payload, partial=(request.method == 'PATCH'))
    eq = update_equipment(pk, actor=request.user, **fields)
    return JsonResponse(
        {
            'status': 'success',
            'detail': 'Оборудование обновлено',
            'equipment': _serialize_equipment(eq),
        }
    )
