# Инструкция сборки Docker-образа для бэкенда Django.
# Собираем чистую Linux-систему с Python 3.12, ставим нужные пакеты и наш код.

# Берем за основу официальный легковесный образ Python 3.12
FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

# Отключаем создание .pyc файлов и буферизацию вывода (чтобы логи сразу летели в консоль)
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Рабочая папка внутри контейнера
WORKDIR /app

# Ставим базовые утилиты Linux:
# - build-essential и libpq-dev нужны для компиляции драйвера базы данных PostgreSQL (psycopg2)
# - curl нужен для проверки доступности сервисов
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Сначала копируем только файл зависимостей, чтобы Docker кэшировал установку библиотек
COPY Back/requirements.txt /app/Back/requirements.txt
RUN pip install --no-cache-dir -r /app/Back/requirements.txt

# Копируем фронтенд (шаблоны, стили) и код бэкенда
COPY Front /app/Front
COPY Back /app/Back

# Переходим в папку с кодом сервера
WORKDIR /app/Back

# Открываем порт 8000 наружу
EXPOSE 8000

# Команда по умолчанию: запуск production веб-сервера Gunicorn
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000"]
