"""
Представления (views) для каталога оборудования и заявок.
Здесь отображаются:
- список всего оборудования с удобным поиском и фильтрами;
- детальная страница прибора с расписанием, когда он занят;
- создание и просмотр заявок на закупку или ремонт.
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models import Q
from django.utils import timezone
from .models import Equipment, Category, EquipmentRequest
from .forms import EquipmentRequestForm


def equipment_list(request):
    """
    Главный каталог оборудования лаборатории.
    Поддерживает:
    - поиск по названию или серийному номеру;
    - фильтрацию по выбранной категории;
    - фильтрацию по статусу (доступно, забронировано, выдано, в ремонте, списано).
    """
    queryset = Equipment.objects.exclude(status='blacklist').select_related('category')

    # 1. Поисковая строка
    q = request.GET.get('q', '').strip()
    if q:
        queryset = queryset.filter(
            Q(name__icontains=q) |
            Q(serial_num__icontains=q)
        )

    # 2. Фильтр по категории
    category_id = request.GET.get('category')
    current_category = None
    if category_id:
        try:
            current_category = Category.objects.get(pk=category_id)
            queryset = queryset.filter(category=current_category)
        except (Category.DoesNotExist, ValueError):
            pass

    # 3. Фильтр по статусу прибора (с поддержкой старых алиасов)
    raw_status = request.GET.get('status')
    status_map = {
        'maintenance': 'repair',
        'written_off': 'blacklist',
    }
    canonical_status = status_map.get(raw_status, raw_status)
    if canonical_status in ('available', 'reserved', 'issued', 'repair', 'blacklist'):
        queryset = queryset.filter(status=canonical_status)

    categories = Category.objects.all()
    is_user_blocked = bool(request.user.is_authenticated and getattr(request.user, 'is_blocked', False))

    return render(request, 'equipment/list.html', {
        'equipment_list': queryset,
        'categories': categories,
        'current_category': current_category,
        'search_query': q,
        'selected_status': raw_status or canonical_status,
        'is_user_blocked': is_user_blocked,
    })


def equipment_detail(request, pk):
    """
    Страница конкретного прибора.
    Показывает полное описание, характеристики и расписание занятости.
    """
    equipment = get_object_or_404(Equipment.objects.select_related('category'), pk=pk)

    # Достаем все актуальные бронирования этой единицы
    active_bookings = equipment.loans.filter(
        status__in=['reserved', 'issued']
    ).order_by('start_time')

    is_user_blocked = bool(request.user.is_authenticated and getattr(request.user, 'is_blocked', False))

    return render(request, 'equipment/detail.html', {
        'equipment': equipment,
        'active_bookings': active_bookings,
        'is_user_blocked': is_user_blocked,
    })


@login_required
def request_create(request):
    """
    Форма подачи заявки: студент или преподаватель просит
    купить новую плату или починить сломанный прибор.
    """
    if request.method == 'POST':
        form = EquipmentRequestForm(request.POST)
        if form.is_valid():
            # Привязываем автора заявки к текущему вошедшему пользователю
            req_obj = form.save(commit=False)
            req_obj.user = request.user
            req_obj.save()
            messages.success(request, f"Заявка '{req_obj.title}' успешно отправлена на рассмотрение!")
            return redirect('equipment:requests_list')
    else:
        form = EquipmentRequestForm()

    return render(request, 'equipment/request_create.html', {
        'form': form
    })


@login_required
def requests_list(request):
    """
    Список заявок на технику.
    Обычные пользователи видят только свои заявки,
    а администраторы кафедры видят вообще все поступившие заявки.
    """
    is_admin = getattr(request.user, 'profile', None) and request.user.profile.is_admin

    if is_admin:
        requests_qs = EquipmentRequest.objects.select_related('user').order_by('-created_at')
    else:
        requests_qs = EquipmentRequest.objects.filter(user=request.user).order_by('-created_at')

    # Можно отфильтровать по статусу: новые, одобренные, выполненные, отклоненные
    status_filter = request.GET.get('status')
    if status_filter in ('pending', 'approved', 'rejected', 'completed'):
        requests_qs = requests_qs.filter(status=status_filter)

    return render(request, 'equipment/requests_list.html', {
        'requests': requests_qs,
        'selected_status': status_filter,
        'is_admin': is_admin,
    })


@login_required
@require_POST
def request_status_update(request, pk):
    """
    Быстрое изменение статуса заявки администратором (одобрить, отклонить, завершить).
    Доступно только лаборантам и сотрудникам с правами admin.
    """
    profile = getattr(request.user, 'profile', None)
    if not (profile and profile.is_admin):
        messages.error(request, "Только администратор может изменять статус заявки.")
        return redirect('equipment:requests_list')

    req_obj = get_object_or_404(EquipmentRequest, pk=pk)
    new_status = request.POST.get('status')

    if new_status in ('pending', 'approved', 'rejected', 'completed'):
        req_obj.status = new_status
        req_obj.resolved_by = request.user
        req_obj.resolved_at = timezone.now()
        req_obj.save(update_fields=['status', 'resolved_by', 'resolved_at'])
        messages.success(request, f"Статус заявки #{req_obj.id} изменен на: {req_obj.get_status_display()}.")

    return redirect('equipment:requests_list')
