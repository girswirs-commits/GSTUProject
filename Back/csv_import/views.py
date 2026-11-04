"""
Представления (views) для загрузки CSV-файлов со студентами и сотрудниками.
Здесь администратор может загрузить файл со списком людей или скачать готовый шаблон,
чтобы заполнить его в Excel.
"""

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse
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
                    f"синхронизировано с Keycloak: {report['synced_keycloak']}."
                )
            else:
                messages.error(request, "Ошибки валидации структуры CSV-файла. Данные не были сохранены.")
    else:
        # Просто открыли страницу
        form = CSVUploadForm()

    return render(request, 'csv_import/upload.html', {
        'form': form,
        'report': report,
    })


@login_required
def download_sample_csv(request):
    """
    Кнопка 'Скачать образец CSV'.
    Генерирует правильный файл-пример, чтобы администратор мог открыть его в Excel,
    посмотреть формат колонок и заполнить своими студентами.
    """
    # Содержимое файла-примера
    content = "email,first_name,last_name,role,group_name,password\n" \
              "ivanov@gstu.by,Иван,Иванов,user,ИТ-31,secret123\n" \
              "petrov@gstu.by,Петр,Петров,user,ИТ-32,pass456\n" \
              "admin_lab@gstu.by,Сергей,Лаборантов,admin,Кафедра ИТ,AdminSecure789\n"

    # Отдаем файл на скачивание браузеру
    response = HttpResponse(content, content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="users_sample.csv"'
    return response
