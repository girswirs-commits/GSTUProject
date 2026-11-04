"""
Парсер и валидатор CSV-файлов со студентами и преподавателями.
Этот модуль построчно читает загруженный файл, проверяет кодировку,
наличие нужных колонок, правильность email и допустимость ролей (user/admin).
Если хоть в одной строчке есть ошибка — весь файл бракуется, чтобы не сломать базу.
"""

import csv
import io
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

# Обязательные колонки, которые должны быть в первой строчке CSV
REQUIRED_COLUMNS = {'email', 'first_name', 'last_name', 'role'}
# Разрешенные роли
VALID_ROLES = {'user', 'admin'}


def parse_and_validate_csv(csv_file):
    """
    Разбирает CSV-файл и проверяет его содержимое:
    1. Распознает кодировку (UTF-8 с BOM или Windows cp1251).
    2. Автоматически определяет разделитель (запятая или точка с запятой).
    3. Проверяет наличие всех необходимых колонок в заголовке.
    4. Проверяет каждую строку: корректность email, заполненность имени и фамилии, роль.
    5. Возвращает список разобранных строк или список всех найденных ошибок.
    """
    errors = []
    rows = []

    # Пробуем прочитать файл в UTF-8 (с поддержкой Excel BOM)
    try:
        content = csv_file.read().decode('utf-8-sig')
    except UnicodeDecodeError:
        # Если не вышло — пробуем стандартную кодировку Windows Excel (cp1251)
        try:
            csv_file.seek(0)
            content = csv_file.read().decode('cp1251')
        except UnicodeDecodeError:
            return [], ["Не удалось прочитать файл. Убедитесь, что кодировка файла UTF-8."]

    # Проверка на пустой файл
    if not content.strip():
        return [], ["Загруженный CSV-файл пуст."]

    # Автоматически определяем, чем разделены колонки: запятыми или точками с запятой
    first_line = content.splitlines()[0]
    delimiter = ';' if ';' in first_line and ',' not in first_line else ','

    # Создаем построчный читатель CSV по именам колонок
    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)

    # Проверяем, есть ли вообще заголовок
    if not reader.fieldnames:
        return [], ["В CSV-файле отсутствует строка заголовков."]

    # Сверяем названия колонок (не обращая внимания на регистр букв)
    fieldnames = {f.strip().lower() for f in reader.fieldnames if f}
    missing_columns = REQUIRED_COLUMNS - fieldnames
    if missing_columns:
        return [], [f"Отсутствуют обязательные колонки: {', '.join(sorted(missing_columns))}."]

    # Теперь проверяем каждую строчку данных
    for row_num, raw_row in enumerate(reader, start=2):
        # Очищаем данные от лишних пробелов по краям
        row = {k.strip().lower(): v.strip() for k, v in raw_row.items() if k}

        email = row.get('email', '')
        first_name = row.get('first_name', '')
        last_name = row.get('last_name', '')
        role = row.get('role', '').lower()
        group_name = row.get('group_name', '')
        password = row.get('password', '')

        row_errors = []

        # Проверка email
        if not email:
            row_errors.append("Email не может быть пустым.")
        else:
            try:
                validate_email(email)
            except ValidationError:
                row_errors.append(f"Некорректный формат email '{email}'.")

        # Проверка имени и фамилии
        if not first_name:
            row_errors.append("Имя (first_name) обязательно.")
        if not last_name:
            row_errors.append("Фамилия (last_name) обязательна.")

        # Проверка роли (должна быть строго user или admin)
        if role not in VALID_ROLES:
            row_errors.append(f"Недопустимая роль '{role}'. Допустимы только 'user' или 'admin'.")

        # Если в строке нашлись ошибки — записываем их в общий список
        if row_errors:
            for err in row_errors:
                errors.append(f"Строка {row_num} [{email or 'без email'}]: {err}")
        else:
            # Строка правильная — сохраняем в список готовых к импорту
            rows.append({
                'row_num': row_num,
                'email': email,
                'first_name': first_name,
                'last_name': last_name,
                'role': role,
                'group_name': group_name,
                'password': password,
            })

    # Если была хоть одна ошибка — ничего не импортируем, возвращаем список проблем
    if errors:
        return [], errors

    return rows, []
