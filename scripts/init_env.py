#!/usr/bin/env python3
"""Создать новое окружение локального стенда. Python 3.10+, без зависимостей."""
import argparse
from pathlib import Path
import re
import secrets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent.parent / '.env')
    parser.add_argument('--web-port', type=int, default=8000)
    parser.add_argument('--keycloak-port', type=int, default=8080)
    parser.add_argument('--admin-email', default='app-admin@example.test')
    parser.add_argument('--project-name', default='gstu-demo')
    args = parser.parse_args()
    if not all(1 <= p <= 65535 for p in (args.web_port, args.keycloak_port)) or args.web_port == args.keycloak_port:
        parser.error('Нужен порт в диапазоне 1..65535.')
    if not re.fullmatch(r'[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}', args.admin_email):
        parser.error('Нужен ASCII email в нижнем регистре.')
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', args.project_name):
        parser.error('Имя project: a-z, 0-9, дефис и подчёркивание.')
    values = {
        'COMPOSE_PROJECT_NAME': args.project_name,
        'WEB_PORT': str(args.web_port), 'KEYCLOAK_PORT': str(args.keycloak_port),
        'WEB_IMAGE': f'{args.project_name}-web:local',
        'KEYCLOAK_IMAGE': f'{args.project_name}-keycloak:local',
        'FRONTEND_IMAGE': f'{args.project_name}-frontend:local',
        'S3_BUCKET': 'gstu-media',
        'APP_ORIGIN': f'http://localhost:{args.web_port}',
        'KEYCLOAK_SERVER_URL': f'http://localhost:{args.keycloak_port}',
        'ALLOWED_HOSTS': 'localhost,127.0.0.1', 'DEBUG': 'false', 'LOAD_DEMO_DATA': 'true',
        'APP_ADMIN_EMAIL': args.admin_email, 'KC_BOOTSTRAP_ADMIN_USERNAME': 'kc-admin',
    }
    for name in ('SECRET_KEY', 'POSTGRES_ADMIN_PASSWORD', 'APP_DB_PASSWORD', 'KEYCLOAK_DB_PASSWORD',
                 'KC_BOOTSTRAP_ADMIN_PASSWORD', 'APP_ADMIN_PASSWORD', 'OIDC_RP_CLIENT_SECRET',
                 'KEYCLOAK_SERVICE_CLIENT_SECRET', 'S3_ACCESS_KEY', 'S3_SECRET_KEY'):
        values[name] = secrets.token_hex(32)
    try:
        with args.output.open('x', encoding='utf-8', newline='\n') as output:
            args.output.chmod(0o600)
            output.write(''.join(f'{key}={value}\n' for key, value in values.items()))
    except FileExistsError:
        if not args.output.is_file():
            raise
        print(f'{args.output} уже существует. Создание пропущено, файл не изменён.')
        return
    print(f'Окружение создано: {args.output}. Секреты не выводятся.')


if __name__ == '__main__':
    main()
