"""Заявки изменяются атомарно с состоянием прибора и журналом событий."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from bookings.services import event, require_admin
from .models import Category, Equipment, EquipmentRequest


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


ALLOWED_STATUS_CONDITIONS = {
    'available': {'ok'},
    'repair': {'damaged_case', 'broken'},
    'blacklist': {'damaged_case', 'broken', 'lost'},
}


def _validate_status_condition(status, condition):
    allowed = ALLOWED_STATUS_CONDITIONS.get(status)
    if allowed is not None and condition not in allowed:
        raise ValidationError(
            'Несовместимое сочетание статуса и состояния прибора: '
            'для «В эксплуатации» допустимо только «Исправно», '
            'для «На ремонте» — «Неисправно» или «Повреждён корпус», '
            'для «Списано» — «Неисправно», «Повреждён корпус» или «Утеряно».'
        )


@transaction.atomic
def create_equipment(*, actor, category_id, name, serial_num, status='available', condition='ok'):
    require_admin(actor)
    _validate_status_condition(status, condition)
    if not Category.objects.filter(pk=category_id).exists():
        raise ValidationError('Категория не найдена.')
    if Equipment.objects.filter(serial_num=serial_num).exists():
        raise ValidationError('Инвентарный номер уже существует.')
    eq = Equipment.objects.create(
        category_id=category_id,
        name=name,
        serial_num=serial_num,
        status=status,
        condition=condition,
    )
    eq = Equipment.objects.select_related('category').get(pk=eq.pk)
    event(
        actor,
        'equipment_created',
        None,
        eq.status,
        details={'equipment_id': eq.pk, 'serial_num': eq.serial_num, 'name': eq.name},
    )
    return eq


@transaction.atomic
def update_equipment(pk, *, actor, **fields):
    require_admin(actor)
    eq = Equipment.objects.select_for_update(no_key=True).get(pk=pk)
    if 'category_id' in fields and not Category.objects.filter(pk=fields['category_id']).exists():
        raise ValidationError('Категория не найдена.')
    if 'serial_num' in fields and Equipment.objects.filter(serial_num=fields['serial_num']).exclude(pk=pk).exists():
        raise ValidationError('Инвентарный номер уже существует.')

    next_status = fields.get('status', eq.status)
    next_condition = fields.get('condition', eq.condition)
    _validate_status_condition(next_status, next_condition)

    previous_status = eq.status
    changes = {}
    for field_name in ('category_id', 'name', 'serial_num', 'status', 'condition'):
        if field_name in fields:
            old_val = getattr(eq, field_name)
            new_val = fields[field_name]
            if old_val != new_val:
                changes[field_name] = [old_val, new_val]
                setattr(eq, field_name, new_val)

    eq.save()
    eq = Equipment.objects.select_related('category').get(pk=eq.pk)
    event(
        actor,
        'equipment_updated',
        previous_status,
        eq.status,
        details={
            'equipment_id': eq.pk,
            'serial_num': eq.serial_num,
            'name': eq.name,
            'changes': changes,
        },
    )
    return eq


@transaction.atomic
def delete_equipment(pk, *, actor):
    from bookings.models import LoanJournal
    from equipment_media.models import EquipmentDocument, EquipmentImage

    require_admin(actor)
    eq = Equipment.objects.select_for_update(no_key=True).get(pk=pk)
    has_deps = (
        LoanJournal.objects.filter(equipment=eq).exists()
        or EquipmentRequest.objects.filter(equipment=eq).exists()
        or EquipmentImage.objects.filter(equipment=eq).exists()
        or EquipmentDocument.objects.filter(equipment=eq).exists()
    )
    if has_deps:
        raise ValidationError(
            'Нельзя удалить прибор с историей броней, заявками или файлами. '
            'Спишите его (status=blacklist) или удалите файлы.'
        )
    event(
        actor,
        'equipment_deleted',
        eq.status,
        'deleted',
        details={'equipment_id': eq.pk, 'serial_num': eq.serial_num, 'name': eq.name},
    )
    eq.delete()
