"""Заявки изменяются атомарно с состоянием прибора и журналом событий."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from bookings.services import event, require_admin
from .models import Equipment, EquipmentRequest


@transaction.atomic
def create_request(*, actor, request_type, equipment_id=None, requested_item_name=None, description):
    if actor.is_blocked:
        raise ValidationError('Пользователь заблокирован. Новые заявки запрещены.')
    if request_type not in ('repair', 'new'):
        raise ValidationError('request_type должен быть repair или new.')
    equipment = None
    if request_type == 'repair':
        if not equipment_id:
            raise ValidationError('Для ремонта укажите equipment_id.')
        equipment = Equipment.objects.select_for_update(no_key=True).get(pk=equipment_id)
        if equipment.status == 'blacklist' or equipment.condition == 'lost':
            raise ValidationError('Нельзя подать заявку на ремонт списанного или утерянного прибора.')
        requested_item_name = None
    elif not requested_item_name:
        raise ValidationError('Для закупки укажите requested_item_name.')
    req = EquipmentRequest.objects.create(user=actor, request_type=request_type, equipment=equipment,
                                          requested_item_name=requested_item_name, description=description)
    event(actor, 'request_created', None, req.status, request=req)
    return req


@transaction.atomic
def resolve_request(pk, *, actor, status, comment=None):
    require_admin(actor)
    reference = EquipmentRequest.objects.get(pk=pk)
    eq = Equipment.objects.select_for_update(no_key=True).get(pk=reference.equipment_id) if reference.equipment_id else None
    req = EquipmentRequest.objects.select_for_update(no_key=True).get(pk=pk)
    transitions = {'pending': {'approved', 'rejected'},
                   'approved': {'in_progress', 'completed', 'failed', 'rejected'},
                   'in_progress': {'completed', 'failed'}}
    if status not in transitions.get(req.status, set()):
        raise ValidationError('Переход заявки из текущего статуса недоступен.')
    previous = req.status
    req.equipment, req.status = eq, status
    if comment is not None:
        req.admin_comment = comment
    req.resolved_by, req.resolved_at = actor, timezone.now()
    req.save(update_fields=['status', 'admin_comment', 'resolved_by', 'resolved_at'])
    req.sync_equipment_status()
    event(actor, 'request_status', previous, status, request=req, details={'comment': req.admin_comment})
    return req
