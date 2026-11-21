"""Транзакционные операции. Порядок блокировок: владелец -> предмет -> бронь."""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from equipment.models import Equipment, InventoryBatch
from .models import AuditEvent, LoanJournal

ACTIVE = ('reserved', 'issued', 'overdue')


def event(actor, action, previous, new, **objects):
    return AuditEvent.objects.create(actor=actor, action=action, previous_status=previous, new_status=new, **objects)


def require_admin(actor):
    if actor is None or actor.role != 'admin' or actor.is_blocked:
        raise PermissionDenied('Действие доступно только администратору.')


def lock_item(equipment_id, batch_id):
    if equipment_id:
        return Equipment.objects.select_for_update(no_key=True).get(pk=equipment_id), None
    return None, InventoryBatch.objects.select_for_update(no_key=True).get(pk=batch_id)


@transaction.atomic
def create_booking(*, actor, equipment_id=None, inventory_batch_id=None, quantity=1, start_time, due_time):
    if bool(equipment_id) == bool(inventory_batch_id):
        raise ValidationError('Укажите ровно один предмет: equipment_id или inventory_batch_id.')
    owner = get_user_model().objects.select_for_update(no_key=True).get(pk=actor.pk)
    eq, batch = lock_item(equipment_id, inventory_batch_id)
    loan = LoanJournal(user=owner, equipment=eq, inventory_batch=batch, quantity=quantity,
                       start_time=start_time, due_time=due_time, status='reserved')
    loan.save()
    if batch:
        batch.available_quantity -= quantity
        batch.save(update_fields=['available_quantity'])
    event(actor, 'created', None, loan.status, loan=loan)
    return loan


def locked_loan(pk):
    reference = LoanJournal.objects.get(pk=pk)
    owner = get_user_model().objects.select_for_update(no_key=True).get(pk=reference.user_id)
    eq, batch = lock_item(reference.equipment_id, reference.inventory_batch_id)
    loan = LoanJournal.objects.select_for_update(no_key=True).get(pk=pk)
    loan.user, loan.equipment, loan.inventory_batch = owner, eq, batch
    return loan


@transaction.atomic
def transition_booking(pk, *, actor, action, condition='ok'):
    loan = locked_loan(pk)
    previous = loan.status
    if action in ('cancel', 'auto_cancel'):
        if action == 'cancel' and (actor is None or (actor.pk != loan.user_id and actor.role != 'admin')):
            raise PermissionDenied('Можно отменить только свою бронь.')
        if previous != 'reserved':
            if action == 'auto_cancel':
                return loan
            raise ValidationError('Отменить можно только ожидающую бронь.')
        if action == 'auto_cancel' and loan.start_date >= timezone.localdate():
            return loan
        loan.status = 'cancelled'
        fields = ['status']
    elif action == 'issue':
        require_admin(actor)
        if previous != 'reserved':
            raise ValidationError('Выдать можно только ожидающую бронь.')
        if loan.user.is_blocked:
            raise ValidationError('Пользователь заблокирован. Выдача запрещена.')
        if condition not in dict(LoanJournal.CONDITION_CHOICES):
            raise ValidationError('Недопустимое состояние при выдаче.')
        if timezone.now() >= loan.due_time:
            raise ValidationError('Срок брони истёк.')
        # Досрочная выдача допускается, но физически предмет может быть только у одного владельца.
        if loan.equipment:
            if not loan.equipment.is_bookable:
                raise ValidationError('Прибор недоступен по техническому состоянию.')
            if LoanJournal.objects.filter(equipment=loan.equipment, status__in=['issued', 'overdue']).exclude(pk=pk).exists():
                raise ValidationError('Прибор уже выдан. Сначала зарегистрируйте возврат.')
        loan.status, loan.actual_issued_at, loan.condition_on_issue = 'issued', timezone.now(), condition
        fields = ['status', 'actual_issued_at', 'condition_on_issue']
    elif action == 'return':
        require_admin(actor)
        if previous not in ('issued', 'overdue'):
            raise ValidationError('Возврат возможен только после выдачи.')
        if condition not in dict(LoanJournal.CONDITION_CHOICES):
            raise ValidationError('Недопустимое состояние при возврате.')
        loan.status, loan.returned_at, loan.condition_on_return = 'returned', timezone.now(), condition
        fields = ['status', 'returned_at', 'condition_on_return']
        if loan.equipment:
            eq = loan.equipment
            eq.condition = condition
            if condition == 'lost':
                eq.status = 'blacklist'
            elif condition in ('broken', 'damaged_case'):
                eq.status = 'repair'
            elif eq.status not in ('repair', 'blacklist'):
                eq.status = 'available'
            eq.save(update_fields=['condition', 'status'])
    elif action == 'overdue':
        if previous != 'issued' or loan.due_time >= timezone.now():
            return loan
        loan.status = 'overdue'
        fields = ['status']
        if not loan.user.is_blocked:
            set_blocked(loan.user.pk, actor=None, is_blocked=True, reason=f'Просрочка возврата по брони #{loan.pk}')
    else:
        raise ValidationError('Неизвестное действие.')
    if loan.inventory_batch and loan.status in ('cancelled', 'returned'):
        batch = loan.inventory_batch
        if batch.available_quantity + loan.quantity > batch.total_quantity:
            raise ValidationError('Остаток партии противоречит журналу выдач.')
        batch.available_quantity += loan.quantity
        batch.save(update_fields=['available_quantity'])
    loan.save(update_fields=fields)
    event(actor, action, previous, loan.status, loan=loan)
    return loan


@transaction.atomic
def set_blocked(user_id, *, actor, is_blocked, reason=None):
    if actor is not None:
        require_admin(actor)
    User = get_user_model()
    if is_blocked and actor is not None and str(actor.pk) == str(user_id):
        raise ValidationError('Нельзя заблокировать собственную учётную запись')

    target_role = User.objects.filter(pk=user_id).values_list('role', flat=True).first()
    if target_role is None:
        raise User.DoesNotExist(f'Пользователь с id {user_id} не найден')

    if is_blocked and target_role == 'admin':
        # Защита от дедлока: при одновременной блокировке нескольких администраторов
        # сначала детерминированно захватываем блокировки всех администраторов по возрастанию pk
        list(User.objects.select_for_update().filter(role='admin').order_by('pk'))
        user = User.objects.get(pk=user_id)
        remaining_active_admins = (
            User.objects
            .filter(role='admin', is_blocked=False)
            .exclude(pk=user.pk)
            .count()
        )
        if remaining_active_admins < 1:
            raise ValidationError('Нельзя заблокировать последнего активного администратора')
    else:
        user = User.objects.select_for_update(no_key=True).get(pk=user_id)

    previous = 'blocked' if user.is_blocked else 'active'
    user.is_blocked, user.blocked_reason = is_blocked, reason if is_blocked else None
    user.blocked_at = timezone.now() if is_blocked else None
    user.save(update_fields=['is_blocked', 'blocked_reason', 'blocked_at'])
    event(actor, 'block' if is_blocked else 'unblock', previous, 'blocked' if is_blocked else 'active', target_user=user, details={'reason': user.blocked_reason})
    return user
