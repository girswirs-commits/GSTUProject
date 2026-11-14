"""Ограниченный CSV без паролей; импортирует обычных пользователей роли user."""
import csv
import io

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

REQUIRED_COLUMNS = {'email', 'first_name', 'last_name', 'role'}
ALLOWED_COLUMNS = REQUIRED_COLUMNS | {'group_name'}
MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 1000


def parse_and_validate_csv(csv_file):
    raw = csv_file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        return [], ['Размер CSV не должен превышать 5 МБ.']
    try:
        content = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        try:
            content = raw.decode('cp1251')
        except UnicodeDecodeError:
            return [], ['Не удалось прочитать CSV. Используйте UTF-8.']
    if not content.strip():
        return [], ['CSV пуст.']
    delimiter = ';' if ';' in content.splitlines()[0] and ',' not in content.splitlines()[0] else ','
    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter, strict=True)
    try:
        headers = [name.strip().lower() for name in (reader.fieldnames or [])]
        if len(headers) != len(set(headers)):
            return [], ['В заголовке CSV повторяются названия колонок.']
        if REQUIRED_COLUMNS - set(headers):
            return [], ['Не хватает колонок: ' + ', '.join(sorted(REQUIRED_COLUMNS - set(headers)))]
        if set(headers) - ALLOWED_COLUMNS:
            return [], ['Недопустимые колонки: ' + ', '.join(sorted(set(headers) - ALLOWED_COLUMNS)) + '. Пароли в CSV не принимаются.']
        reader.fieldnames = headers
        rows, errors, seen = [], [], set()
        for number, raw_row in enumerate(reader, 2):
            if number > MAX_ROWS + 1:
                return [], [f'Не более {MAX_ROWS} пользователей в одном файле.']
            if None in raw_row or any(value is None for value in raw_row.values()):
                errors.append(f'Строка {number}: количество значений не совпадает с заголовком.')
                continue
            row = {key: value.strip() for key, value in raw_row.items()}
            row['email'] = row['email'].lower()
            email = row['email']
            issues = []
            try:
                validate_email(email)
            except ValidationError:
                issues.append('некорректный email')
            if email in seen:
                issues.append('email повторяется в файле')
            seen.add(email)
            for key, limit in (('email', 254), ('first_name', 150), ('last_name', 150), ('group_name', 50)):
                value = row.get(key, '')
                if len(value) > limit or (key in REQUIRED_COLUMNS and not value):
                    issues.append(f'проверьте {key}, максимум {limit} символов')
            if row['role'] != 'user':
                issues.append('в CSV допустима роль user; admin создаётся отдельно')
            if issues:
                errors.append(f"Строка {number}: {'; '.join(issues)}.")
            else:
                row.update(row_num=number, group_name=row.get('group_name', ''))
                rows.append(row)
            if len(errors) >= 100:
                return [], errors + ['Показаны первые 100 ошибок.']
    except csv.Error:
        return [], ['Неверная структура CSV или слишком длинное значение.']
    if not rows and not errors:
        errors.append('В CSV нет пользователей.')
    return ([], errors) if errors else (rows, [])
