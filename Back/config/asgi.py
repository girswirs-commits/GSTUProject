"""
Точка входа для асинхронных ASGI серверов (например, Uvicorn/Daphne).
Нужна, если в проекте будут асинхронные задачи или веб-сокеты.
"""

import os
from django.core.asgi import get_asgi_application

# Указываем путь к настройкам
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Инициализируем ASGI приложение
application = get_asgi_application()
