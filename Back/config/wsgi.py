"""
Точка входа для WSGI веб-серверов (например, Gunicorn в продакшне).
Этот файл передает входящие HTTP-запросы в Django.
"""

import os
from django.core.wsgi import get_wsgi_application

# Указываем, откуда брать настройки проекта
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Создаем приложение, с которым общается веб-сервер
application = get_wsgi_application()
