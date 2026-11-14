#!/usr/bin/env python
"""
Главная утилита командной строки Django.
Через этот файл мы выполняем команды: запускаем сервер (runserver),
применяем миграции (migrate), создаем суперпользователя и синхронизируем данные.
"""

import os
import sys
from pathlib import Path


def main():
    """Точка запуска административных задач."""
    # Пытаемся автоматически подгрузить переменные из файла .env,
    # чтобы не приходилось задавать их вручную в терминале
    try:
        from dotenv import load_dotenv
        base_dir = Path(__file__).resolve().parent
        env_path = base_dir.parent / '.env'
        if env_path.exists():
            load_dotenv(env_path)
        else:
            load_dotenv(base_dir / '.env')
    except ImportError:
        pass

    # Указываем Django, какой модуль настроек использовать по умолчанию
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

    # Пробуем вызвать команду Django из терминала
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Не удалось импортировать Django. Проверьте, установлено ли окружение "
            "и активирован ли virtualenv."
        ) from exc

    # Передаем аргументы из командной строки дальше в ядро Django
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
