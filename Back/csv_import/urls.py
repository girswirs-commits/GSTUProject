"""
Маршруты (URL) для импорта пользователей из CSV.
Задает адреса для страницы загрузки файла и скачивания образца.
"""

from django.urls import path
from . import views

# Пространство имен для ссылок приложения (например, {% url 'csv_import:upload' %})
app_name = 'csv_import'

urlpatterns = [
    # Страница загрузки CSV-файла со списком пользователей
    path('upload/', views.csv_upload_view, name='upload'),
    # Ссылка для скачивания эталонного файла-примера
    path('sample/', views.download_sample_csv, name='sample'),
]
