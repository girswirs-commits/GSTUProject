"""
Представления (views) для каталога оборудования и заявок.
Здесь отображаются:
- список всего оборудования с удобным поиском и фильтрами;
- детальная страница прибора с расписанием, когда он занят;
- создание и просмотр заявок на закупку или ремонт.
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.utils import timezone
from .models import Equipment, Category, EquipmentRequest
from .forms import EquipmentRequestForm


def equipment_list(request):
    """
    Главный каталог оборудования лаборатории.
    Поддерживает:
    - поиск по названию, инвентарному номеру или описанию;
    - фильтрацию по выбранной категории;
    - фильтрацию по статусу (доступно, на ремонте, списано).
    """
    # Берем только активные приборы и сразу подгружаем их категории (select_related для оптимизации)
    queryset = Equipment.objects.filter(is_active=True).select_related('category')

    # 1. Поисковая строка
    q = request.GET.get('q', '').strip()
    if q:
        queryset = queryset.filter(
            Q(name__icontains=q) |
            Q(inventory_number__icontains=q) |
            Q(description__icontains=q)
        )

    # 2. Фильтр по категории (по slug)
    category_slug = request.GET.get('category')
    current_category = None
    if category_slug:
        current_category = get_object_or_404(Category, slug=category_slug)
        queryset = queryset.filter(category=current_category)

    # 3. Фильтр по статусу прибора
    status_filter = request.GET.get('status')
    if status_filter in ('available', 'maintenance', 'written_off'):
        queryset = queryset.filter(status=status_filter)

    categories = Category.objects.all()

    return render(request, 'equipment/list.html', {
        'equipment_list': queryset,
        'categories': categories,
        'current_category': current_category,
        'search_query': q,
        'selected_status': status_filter,
    })


def equipment_detail(request, pk):
    """
    Страница конкретного прибора.
    Показывает полное описание, характеристики и календарь занятости:
    студент сразу видит, на какие даты прибор уже забронирован другими.
    """
    equipment = get_object_or_404(Equipment.objects.select_related('category'), pk=pk)

    # Достаем все актуальные и будущие бронирования этой железки
    active_bookings = equipment.bookings.filter(
        status__in=['active', 'issued'],
        end_date__gte=timezone.now().date()
    ).order_by('start_date')

    return render(request, 'equipment/detail.html', {
        'equipment': equipment,
        'active_bookings': active_bookings,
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
        req_obj.save()
        messages.success(request, f"Статус заявки #{req_obj.id} изменен на: {req_obj.get_status_display()}.")

    return redirect('equipment:requests_list')
