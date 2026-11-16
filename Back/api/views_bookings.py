"""
API эндпоинты для бронирования оборудования и методичек пользователями.
"""

from datetime import datetime, time
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from .decorators import api_login_required, parse_json_request
from bookings.models import LoanJournal
from equipment.models import Equipment, InventoryBatch


def _parse_datetime(dt_str, is_end=False):
    """
    Парсит строку даты или даты-времени в aware datetime.
    Поддерживает форматы 'YYYY-MM-DD' и 'YYYY-MM-DDTHH:MM[:SS]...'.
    """
    if not dt_str:
        return None
    dt_str = str(dt_str).strip()
    tz = timezone.get_current_timezone()

    # Попытка парсинга полной даты-времени
    try:
        dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
        if timezone.is_naive(dt):
            return timezone.make_aware(dt, tz)
        return dt
    except ValueError:
        pass

    # Попытка парсинга даты 'YYYY-MM-DD'
    try:
        d = datetime.strptime(dt_str, '%Y-%m-%d').date()
        target_time = time(18, 0) if is_end else time(9, 0)
        return timezone.make_aware(datetime.combine(d, target_time), tz)
    except ValueError:
        return None


@require_http_methods(['GET', 'POST'])
@api_login_required
def bookings_collection(request):
    """
    GET: Список бронирований текущего пользователя.
    POST: Создание новой брони (штучное оборудование или методичка).
    """
    if request.method == 'GET':
        qs = LoanJournal.objects.filter(user=request.user).select_related(
            'equipment', 'equipment__category', 'inventory_batch', 'inventory_batch__category'
        ).order_by('-created_at')

        status_filter = request.GET.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)

        data = []
        for loan in qs:
            item_type = 'equipment' if loan.equipment_id else 'inventory_batch'
            item_name = loan.equipment.name if loan.equipment else (loan.inventory_batch.name if loan.inventory_batch else 'Удаленный предмет')
            serial_num = loan.equipment.serial_num if loan.equipment else None
            data.append({
                'id': loan.id,
                'item_type': item_type,
                'item_name': item_name,
                'serial_num': serial_num,
                'quantity': loan.quantity,
                'start_time': loan.start_time.isoformat() if loan.start_time else None,
                'due_time': loan.due_time.isoformat() if loan.due_time else None,
                'actual_issued_at': loan.actual_issued_at.isoformat() if loan.actual_issued_at else None,
                'returned_at': loan.returned_at.isoformat() if loan.returned_at else None,
                'status': loan.status,
                'status_display': loan.get_status_display(),
                'created_at': loan.created_at.isoformat() if loan.created_at else None,
            })
        return JsonResponse(data, safe=False)

    # POST: Создание бронирования
    payload, err_resp = parse_json_request(request)
    if err_resp:
        return err_resp

    equipment_id = payload.get('equipment_id')
    batch_id = payload.get('inventory_batch_id')
    quantity = int(payload.get('quantity', 1))
    start_time_raw = payload.get('start_time')
    due_time_raw = payload.get('due_time')

    start_time = _parse_datetime(start_time_raw, is_end=False)
    due_time = _parse_datetime(due_time_raw, is_end=True)

    if not start_time or not due_time:
        return JsonResponse({
            'error': 'Bad Request',
            'detail': 'Необходимо указать корректные даты start_time и due_time (в формате YYYY-MM-DD или ISO)'
        }, status=400)

    try:
        with transaction.atomic():
            loan = LoanJournal(
                user=request.user,
                start_time=start_time,
                due_time=due_time,
                quantity=quantity,
                status='reserved'
            )

            if equipment_id:
                try:
                    eq = Equipment.objects.select_for_update().get(pk=equipment_id)
                except Equipment.DoesNotExist:
                    return JsonResponse({'error': 'Not Found', 'detail': 'Выбранное оборудование не найдено'}, status=404)
                loan.equipment = eq
                loan.inventory_batch = None

            elif batch_id:
                try:
                    batch = InventoryBatch.objects.select_for_update().get(pk=batch_id)
                except InventoryBatch.DoesNotExist:
                    return JsonResponse({'error': 'Not Found', 'detail': 'Выбранная партия методичек не найдена'}, status=404)
                loan.inventory_batch = batch
                loan.equipment = None
            else:
                return JsonResponse({
                    'error': 'Bad Request',
                    'detail': 'Необходимо указать equipment_id или inventory_batch_id'
                }, status=400)

            # Вызов бизнес-валидации модели
            loan.full_clean()

            # Если партия - уменьшаем доступное количество
            if loan.inventory_batch:
                loan.inventory_batch.available_quantity -= loan.quantity
                loan.inventory_batch.save(update_fields=['available_quantity'])

            loan.save()
            if loan.equipment_id:
                Equipment.objects.filter(pk=loan.equipment_id).update(status='reserved')

            item_title = loan.equipment.name if loan.equipment else loan.inventory_batch.name
            return JsonResponse({
                'status': 'success',
                'detail': f"Успешно забронировано: {item_title}",
                'booking': {
                    'id': loan.id,
                    'item_name': item_title,
                    'quantity': loan.quantity,
                    'start_time': loan.start_time.isoformat(),
                    'due_time': loan.due_time.isoformat(),
                    'booking_status': loan.status,
                }
            }, status=201)

    except ValidationError as e:
        msg = e.messages[0] if hasattr(e, 'messages') else str(e)
        return JsonResponse({'error': 'Bad Request', 'detail': msg}, status=400)
    except IntegrityError:
        return JsonResponse({
            'error': 'Conflict',
            'detail': 'Ошибка базы данных: пересечение с существующим бронированием (аппаратная защита PostgreSQL).'
        }, status=400)


@require_POST
@api_login_required
def cancel_booking(request, pk):
    """
    Отмена бронирования пользователем (до момента выдачи).
    """
    is_admin = (getattr(request.user, 'role', '') == 'admin')
    with transaction.atomic():
        try:
            loan = LoanJournal.objects.select_for_update().get(pk=pk)
        except LoanJournal.DoesNotExist:
            return JsonResponse({'error': 'Not Found', 'detail': f'Бронь #{pk} не найдена'}, status=404)

        if not is_admin and loan.user_id != request.user.id:
            return JsonResponse({'error': 'Forbidden', 'detail': 'Вы можете отменять только свои бронирования'}, status=403)

        if loan.status != 'reserved':
            return JsonResponse({
                'error': 'Bad Request',
                'detail': f'Нельзя отменить бронирование со статусом "{loan.get_status_display()}". Отмена возможна только для ожидающих броней.'
            }, status=400)

        loan.status = 'cancelled'
        loan.save(update_fields=['status'])
        if loan.equipment_id:
            has_other = LoanJournal.objects.filter(
                equipment_id=loan.equipment_id,
                status__in=['reserved', 'issued', 'overdue']
            ).exclude(pk=pk).exists()
            if not has_other:
                Equipment.objects.filter(pk=loan.equipment_id).update(status='available')

        # Если это была партия методичек — возвращаем количество
        if loan.inventory_batch:
            loan.inventory_batch.available_quantity += loan.quantity
            loan.inventory_batch.save(update_fields=['available_quantity'])

    return JsonResponse({
        'status': 'success',
        'detail': f'Бронирование #{pk} успешно отменено',
        'booking_id': pk,
        'booking_status': 'cancelled'
    })
