"""
Представления (views) для работы с бронированием оборудования.
Здесь пользователь может забронировать себе нужный прибор, посмотреть свои брони или отменить их,
а администратор кафедры может управлять выдачей железок на руки и отмечать их возврат.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.views.decorators.http import require_POST
from .models import Booking
from .forms import BookingForm
from equipment.models import Equipment


@login_required
def booking_create(request):
    """
    Страница создания нового бронирования.
    Сюда попадает пользователь, когда нажимает 'Забронировать'.
    """
    # Сначала проверяем: вдруг этот пользователь заблокирован за просрочки?
    profile = getattr(request.user, 'profile', None)
    if profile and profile.is_blocked:
        messages.error(
            request,
            f"Вы заблокированы за нарушение правил: {profile.block_reason or 'Неизвестная причина'}. Оформление бронирования невозможно."
        )
        return redirect('accounts:profile')

    # Если в ссылке был передан конкретный ID оборудования (?equipment=123),
    # находим его, чтобы сразу подставить в выпадающий список
    initial_equipment = None
    equipment_id = request.GET.get('equipment')
    if equipment_id:
        try:
            initial_equipment = Equipment.objects.get(pk=equipment_id, is_active=True)
        except Equipment.DoesNotExist:
            pass

    # Если пользователь нажал кнопку отправки формы (POST)
    if request.method == 'POST':
        form = BookingForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                # Создаем объект, но пока не сохраняем в базу, чтобы привязать автора
                booking = form.save(commit=False)
                booking.user = request.user
                booking.status = 'active'
                booking.save()
                messages.success(
                    request,
                    f"Оборудование '{booking.equipment.name}' успешно забронировано с {booking.start_date} по {booking.end_date}!"
                )
                return redirect('bookings:my_bookings')
            except ValidationError as e:
                # Ошибка бизнес-правил (например, больше 14 дней или уже занято)
                messages.error(request, e.message if hasattr(e, 'message') else str(e))
            except IntegrityError:
                # Сработал защитный замок в PostgreSQL (ExclusionConstraint) на случай одновременных кликов
                messages.error(
                    request,
                    "Ошибка базы данных: пересечение с существующим бронированием. Выберите другой период."
                )
    else:
        # Просто открыли страницу — показываем чистую форму
        form = BookingForm(user=request.user, initial_equipment=initial_equipment)

    return render(request, 'bookings/create.html', {
        'form': form,
        'initial_equipment': initial_equipment,
    })


@login_required
def my_bookings(request):
    """
    Личный кабинет пользователя: список всех его бронирований (активных, завершенных, отмененных).
    """
    # Достаем все брони текущего пользователя с оптимизацией запросов
    bookings_qs = request.user.bookings.select_related(
        'equipment', 'equipment__category'
    ).order_by('-created_at')

    # Если пользователь выбрал фильтр по статусу (например, 'только активные')
    status_filter = request.GET.get('status')
    if status_filter in ['active', 'issued', 'returned', 'cancelled', 'expired']:
        bookings_qs = bookings_qs.filter(status=status_filter)

    return render(request, 'bookings/my_bookings.html', {
        'bookings': bookings_qs,
        'selected_status': status_filter,
    })


@login_required
@require_POST
@transaction.atomic
def booking_cancel(request, pk):
    is_admin = getattr(request.user, 'profile', None) and request.user.profile.is_admin
    queryset = Booking.objects.select_for_update()
    if not is_admin:
        queryset = queryset.filter(user=request.user)
    booking = get_object_or_404(queryset, pk=pk)
    if booking.status == 'active':
        # Отмена не должна повторно валидировать создание: даже заблокированный
        # пользователь вправе освободить собственную бронь.
        Booking.objects.filter(pk=pk).update(status='cancelled')
        messages.success(request, f'Бронирование #{pk} отменено.')
    else:
        messages.warning(request, 'Отменить можно только активную бронь.')
    if is_admin and request.POST.get('from_admin'):
        return redirect('bookings:admin_bookings')
    return redirect('bookings:my_bookings')


@login_required
def admin_bookings(request):
    """
    Журнал бронирований для администратора лаборатории.
    Здесь виден весь поток броней всех студентов и преподавателей кафедры.
    """
    # Доступ только для сотрудников с ролью администратора
    profile = getattr(request.user, 'profile', None)
    if not (profile and profile.is_admin):
        messages.error(request, "Доступ разрешен только администраторам кафедры.")
        return redirect('equipment:list')

    # Загружаем все брони сразу с данными по приборам и пользователям
    bookings_qs = Booking.objects.select_related(
        'equipment', 'equipment__category', 'user', 'user__profile'
    ).order_by('-created_at')

    # Фильтрация по статусу
    status_filter = request.GET.get('status')
    if status_filter in ['active', 'issued', 'returned', 'cancelled', 'expired']:
        bookings_qs = bookings_qs.filter(status=status_filter)

    # Поиск по названию оборудования, инвентарному номеру или email пользователя
    search_query = request.GET.get('q', '').strip()
    if search_query:
        bookings_qs = bookings_qs.filter(
            equipment__name__icontains=search_query
        ) | bookings_qs.filter(
            equipment__inventory_number__icontains=search_query
        ) | bookings_qs.filter(
            user__email__icontains=search_query
        )

    return render(request, 'bookings/admin_bookings.html', {
        'bookings': bookings_qs,
        'selected_status': status_filter,
        'search_query': search_query,
    })


@login_required
@require_POST
@transaction.atomic
def booking_status_action(request, pk, action):
    profile = getattr(request.user, 'profile', None)
    if not (profile and profile.is_admin):
        return HttpResponseForbidden('Действие доступно только администратору.')
    transitions = {'issue': ('active', 'issued'), 'return': ('issued', 'returned')}
    if action not in transitions:
        return HttpResponseBadRequest('Неизвестное действие.')
    booking = get_object_or_404(Booking.objects.select_for_update(), pk=pk)
    source, target = transitions[action]
    if booking.status == source:
        Booking.objects.filter(pk=pk).update(status=target)
        messages.success(request, f'Статус бронирования #{pk} изменён.')
    else:
        messages.warning(request, 'Действие недоступно в текущем статусе бронирования.')
    return redirect('bookings:admin_bookings')
