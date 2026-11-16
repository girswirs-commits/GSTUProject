#!/usr/bin/env python3
"""Проверить DNS nginx после смены IP web/MinIO в отдельном Compose project.

Пример после запуска тестового стека:
python3 infra/nginx/check_dns_recreate.py --project gstu-dns-check-local \
  --env-file /tmp/gstu-dns-check.env

Скрипт не запускает и не удаляет volumes. Старый IP временно занимает контейнер
без слушающего порта, чтобы проверка действительно обнаруживала устаревший DNS.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import time


def run(command, capture=False):
    result = subprocess.run(command, check=True, text=True,
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', required=True)
    parser.add_argument('--env-file', required=True)
    parser.add_argument('--compose-file', action='append')
    args = parser.parse_args()
    if not re.fullmatch(r'gstu-dns-check-[a-z0-9_-]+', args.project):
        parser.error('Разрешён только отдельный project gstu-dns-check-*.')
    root = Path(__file__).resolve().parents[2]
    compose = ['docker', 'compose', '--project-name', args.project,
               '--env-file', str(Path(args.env_file).resolve())]
    for filename in args.compose_file or [root / 'docker-compose.yml']:
        compose += ['-f', str(Path(filename).resolve())]

    def cid(service):
        value = run(compose + ['ps', '-q', service], capture=True)
        if not value or '\n' in value:
            raise RuntimeError(f'Ожидается один работающий контейнер {service}.')
        return value

    def info(container):
        return json.loads(run(['docker', 'inspect', container], capture=True))[0]

    frontend = cid('frontend')
    started = info(frontend)['State']['StartedAt']
    image = info(frontend)['Config']['Image']

    def unchanged():
        if cid('frontend') != frontend or info(frontend)['State']['StartedAt'] != started:
            raise RuntimeError('Frontend был пересоздан или перезапущен.')

    def check_web():
        for path in ('/index.html', '/profile.html', '/admin.html', '/health/', '/api/equipment/'):
            run(['docker', 'exec', frontend, 'wget', '-q', '-O', '/dev/null',
                 'http://127.0.0.1' + path])

    def retry(check):
        deadline = time.monotonic() + 40
        while True:
            try:
                check()
                return
            except subprocess.CalledProcessError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(1)

    def s3(*flags):
        run(compose + ['exec', '-T', 'web', 'python', 'manage.py', 'check_media_storage',
                       '--connect-origin', 'http://frontend', *flags])

    def recreate(service, check):
        old_container = cid(service)
        network, endpoint = next(iter(info(old_container)['NetworkSettings']['Networks'].items()))
        old_ip = endpoint['IPAddress']
        reservations = []
        recreated = False
        try:
            run(compose + ['stop', service])
            run(compose + ['rm', '-f', service])
            # Автоматические Compose subnets не разрешают docker run --ip.
            # Занимаем освобождённые адреса обычным allocator до нужного старого IP.
            for index in range(16):
                reservation = args.project + '-dns-reservation-' + service + '-' + str(index)
                container = run(['docker', 'create', '--name', reservation, '--network', network,
                                 '--entrypoint', '/bin/sh', image, '-c', 'sleep 300'], capture=True)
                reservations.append(container)
                run(['docker', 'start', container], capture=True)
                address = info(container)['NetworkSettings']['Networks'][network]['IPAddress']
                if address == old_ip:
                    break
            else:
                raise RuntimeError(f'Не удалось зарезервировать старый IP {old_ip}.')
            run(compose + ['up', '-d', '--no-deps', service])
            recreated = True
            new_ip = info(cid(service))['NetworkSettings']['Networks'][network]['IPAddress']
            if old_ip == new_ip:
                raise RuntimeError(f'{service}: IP не изменился, проверка недействительна.')
            retry(check)
            unchanged()
            print(f'{service}: {old_ip} -> {new_ip}; nginx recovered without restart.', flush=True)
        finally:
            for container in reservations:
                run(['docker', 'rm', '-f', container], capture=True)
            if not recreated:
                run(compose + ['up', '-d', '--no-deps', service])

    run(['docker', 'exec', frontend, 'nginx', '-t'])
    check_web()
    s3('--keep')
    recreate('web', check_web)
    recreate('minio', lambda: s3('--existing', '--keep'))
    s3('--existing')
    unchanged()
    print('PASS: real pages/API and signed S3 GET work after web/MinIO IP changes; frontend unchanged.')


if __name__ == '__main__':
    main()
