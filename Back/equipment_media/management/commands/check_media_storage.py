"""Воспроизводимая проверка приватного S3 через приложение и внешний nginx."""
from urllib.parse import urlsplit, urlunsplit
import requests
from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from equipment_media import storage


class Command(BaseCommand):
    help = 'Проверить S3 put/read, подписанный GET через nginx и delete.'

    def add_arguments(self, parser):
        parser.add_argument('--connect-origin', default='',
                            help='Адрес nginx внутри сети контейнеров, например http://frontend.')
        parser.add_argument('--keep', action='store_true', help='Оставить контрольный объект до перезапуска.')
        parser.add_argument('--existing', action='store_true', help='Проверить объект, оставленный --keep.')

    def handle(self, **options):
        key = 'checks/storage-persistence.txt'
        content = b'GSTU storage persistence check\n'
        call_command('init_media_bucket')
        if not options['existing']:
            storage.put(key, content, 'text/plain')
        call_command('init_media_bucket')  # повторная подготовка сохраняет объекты
        if storage.read(key) != content:
            raise CommandError('S3 read differs from uploaded content.')
        signed_url = storage.url(key)
        parts = urlsplit(signed_url)
        headers = {}
        if options['connect_origin']:
            target = urlsplit(options['connect_origin'])
            signed_url = urlunsplit((target.scheme, target.netloc, parts.path, parts.query, ''))
            headers['Host'] = parts.netloc
        response = requests.get(signed_url, headers=headers, timeout=15)
        if response.status_code != 200 or response.content != content:
            raise CommandError(f'Signed public GET failed: HTTP {response.status_code}.')
        unsigned = signed_url.split('?', 1)[0]
        if requests.get(unsigned, headers=headers, timeout=15).status_code != 403:
            raise CommandError('Bucket must reject unsigned requests.')
        if not options['keep']:
            storage.delete(key)
            try:
                storage.client().head_object(Bucket=settings.S3_BUCKET, Key=key)
            except ClientError as exc:
                if str(exc.response['Error']['Code']) not in ('404', 'NoSuchKey', 'NotFound'):
                    raise
            else:
                raise CommandError('Object still exists after delete.')
        self.stdout.write('S3 put/read, repeated init and signed nginx GET verified.' +
                          (' Object kept for restart check.' if options['keep'] else ' Delete verified.'))
