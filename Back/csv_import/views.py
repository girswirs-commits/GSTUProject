"""
Представления (views) для загрузки CSV-файлов со студентами и сотрудниками.
Здесь администратор может загрузить файл со списком людей или скачать готовый шаблон,
чтобы заполнить его в Excel.
"""

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, HttpResponseForbidden
from keycloak_sync.models import SyncJob
from .forms import CSVUploadForm
from .services import import_users_from_csv


@login_required
def csv_upload_view(request):
    """
    Страница загрузки CSV-файла в панели администратора.
    Принимает файл, отправляет его на обработку и показывает красивую таблицу с результатами.
    """
    # Проверяем, что зашел именно администратор кафедры
    profile = getattr(request.user, 'profile', None)
    if not (profile and profile.is_admin):
        messages.error(request, "Доступ к импорту пользователей разрешен только администраторам.")
        return redirect('equipment:list')

    report = None

    # Если нажали кнопку 'Загрузить файл'
    if request.method == 'POST':
        form = CSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = request.FILES['csv_file']
            # Запускаем импорт и синхронизацию с Keycloak
            report = import_users_from_csv(csv_file)
            if report['success']:
                messages.success(
                    request,
                    f"Импорт завершен! Обработано записей: {report['total']}. "
                    f"Создано в Django: {report['created_django']}, "
                    f"обновлено: {report['updated_django']}, "
                    f"ожидает синхронизации: {report['queued']}."
                )
            else:
                messages.error(request, "Ошибки валидации структуры CSV-файла. Данные не были сохранены.")
    else:
        # Просто открыли страницу
        form = CSVUploadForm()

    return render(request, 'csv_import/upload.html', {
        'form': form,
        'report': report,
        'sync_jobs': SyncJob.objects.select_related('user').order_by('-updated_at')[:100],
    })


@login_required
def download_sample_csv(request):
    """
    Кнопка 'Скачать образец CSV'.
    Генерирует правильный файл-пример, чтобы администратор мог открыть его в Excel,
    посмотреть формат колонок и заполнить своими студентами.
    """
    if not (getattr(request.user, 'profile', None) and request.user.profile.is_admin):
        return HttpResponseForbidden('Образец доступен администратору.')

    # Содержимое файла-примера
    content = "email,first_name,last_name,role,group_name\n" \
              "ivan@example.test,Иван,Иванов,user,ИТ-31\n" \
              "petr@example.test,Пётр,Петров,user,Кафедра ИТ\n"

    # Отдаем файл на скачивание браузеру
    response = HttpResponse(content, content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="users_sample.csv"'
    return response
