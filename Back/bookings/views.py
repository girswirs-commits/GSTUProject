"""
Представления (views) для работы с бронированием оборудования.
Здесь пользователь может забронировать себе нужный прибор, посмотреть свои брони или отменить их,
а администратор кафедры может управлять выдачей железок на руки и отмечать их возврат.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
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
def booking_cancel(request, pk):
    """
    Отмена бронирования.
    Обычный пользователь может отменить только свою бронь, а админ — любую.
    """
    booking = get_object_or_404(Booking, pk=pk)
    is_admin = getattr(request.user, 'profile', None) and request.user.profile.is_admin

    # Проверка прав: чужие брони отменять нельзя, если ты не админ
    if booking.user != request.user and not is_admin:
        messages.error(request, "У вас нет прав для отмены этого бронирования.")
        return redirect('bookings:my_bookings')

    # Отменить можно только активную бронь (выданное на руки оборудование отменить нельзя — его надо вернуть)
    if booking.status != 'active':
        messages.warning(request, f"Нельзя отменить бронирование со статусом '{booking.get_status_display()}'.")
        return redirect('bookings:my_bookings')

    booking.status = 'cancelled'
    booking.save()
    messages.success(request, f"Бронирование #{booking.id} успешно отменено.")

    # Если действие совершал админ из панели управления — возвращаем его туда
    if is_admin and request.GET.get('from_admin'):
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
def booking_status_action(request, pk, action):
    """
    Быстрые действия администратора по выдаче и возврату оборудования:
    - issue: студент пришел в лабораторию и забрал прибор (active -> issued)
    - return: студент принес прибор обратно (issued -> returned)
    """
    # Проверяем, что запрос делает именно администратор
    profile = getattr(request.user, 'profile', None)
    if not (profile and profile.is_admin):
        messages.error(request, "Доступ разрешен только администраторам кафедры.")
        return redirect('equipment:list')

    booking = get_object_or_404(Booking, pk=pk)

    # Выдача оборудования на руки
    if action == 'issue':
        if booking.status == 'active':
            booking.status = 'issued'
            booking.save()
            messages.success(request, f"Оборудование #{booking.equipment.inventory_number} выдано пользователю {booking.user.email}.")
        else:
            messages.warning(request, f"Невозможно выдать оборудование из статуса '{booking.get_status_display()}'.")

    # Возврат оборудования на склад кафедры
    elif action == 'return':
        if booking.status in ['issued', 'active']:
            booking.status = 'returned'
            booking.save()
            messages.success(request, f"Оборудование #{booking.equipment.inventory_number} успешно принято обратно в лабораторию.")
        else:
            messages.warning(request, f"Невозможно вернуть оборудование из статуса '{booking.get_status_display()}'.")

    return redirect('bookings:admin_bookings')
