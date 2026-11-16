"""Тестовая БД: тот же упорядоченный SQL, затем служебные Django migrations.

Liquibase clean/repeat проверяется отдельным Compose job. Здесь используются
SQL-файлы master changelog без изменения unmanaged=False в моделях.
"""
import re
import hashlib
from pathlib import Path
from unittest.mock import patch
import psycopg2
from django.conf import settings
from django.db import connections
from django.test.runner import DiscoverRunner


def bootstrap_test_schema(connection, name):
    if not name.startswith('test_'):
        raise RuntimeError('SQL bootstrap разрешён только для БД test_*.')
    config = connection.get_connection_params()
    config['dbname'] = name
    config.pop('options', None)
    root = Path(settings.BASE_DIR).parent / 'liquibase_migration'
    files = re.findall(r'file:\s*(\S+\.sql)', (root / 'db.changelog-master.yaml').read_text())
    fingerprint = hashlib.sha256(''.join((root / f).read_text() for f in files).encode()).hexdigest()
    with psycopg2.connect(**config) as db:
        with db.cursor() as cursor:
            cursor.execute("SELECT to_regclass('app.users')")
            if cursor.fetchone()[0] is not None:
                cursor.execute("SELECT to_regclass('app.test_schema_fingerprint')")
                if cursor.fetchone()[0] is None:
                    raise RuntimeError('Тестовая БД без fingerprint: пересоздайте её без --keepdb.')
                cursor.execute('SELECT fingerprint FROM app.test_schema_fingerprint')
                if cursor.fetchone()[0] != fingerprint:
                    raise RuntimeError('SQL изменился: пересоздайте тестовую БД без --keepdb.')
                return
            for filename in files:
                cursor.execute((root / filename).read_text())
            cursor.execute('CREATE TABLE app.test_schema_fingerprint (fingerprint text NOT NULL)')
            cursor.execute('INSERT INTO app.test_schema_fingerprint VALUES (%s)', [fingerprint])


class LiquibaseSchemaRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        if self.parallel > 1:
            raise RuntimeError('SQL test runner поддерживает только --parallel=1.')
        self._schema_patches = []
        for connection in connections.all():
            if connection.vendor != 'postgresql':
                raise RuntimeError('Для тестов unmanaged-схемы требуется PostgreSQL.')
            original = connection.creation._create_test_db

            def create(verbosity, autoclobber, keepdb=False, original=original, connection=connection):
                target = connection.creation._get_test_db_name()
                if not target.startswith('test_') or target == connection.settings_dict['NAME']:
                    raise RuntimeError('Тестовая БД должна иметь отдельное имя test_*.')
                name = original(verbosity, autoclobber, keepdb)
                bootstrap_test_schema(connection, name)
                return name

            patcher = patch.object(connection.creation, '_create_test_db', create)
            patcher.start()
            self._schema_patches.append(patcher)
        try:
            result = super().setup_databases(**kwargs)
        finally:
            for patcher in self._schema_patches:
                patcher.stop()
        # TransactionTestCase должен очищать также unmanaged бизнес-таблицы.
        self._flush_patches = []
        for connection in connections.all():
            def table_names(only_existing=False, include_views=True, connection=connection):
                return [name for name in connection.introspection.table_names(include_views=include_views)
                        if name not in ('django_migrations', 'databasechangelog', 'databasechangeloglock', 'test_schema_fingerprint')]
            patcher = patch.object(connection.introspection, 'django_table_names', table_names)
            patcher.start()
            self._flush_patches.append(patcher)
        return result

    def teardown_databases(self, old_config, **kwargs):
        try:
            super().teardown_databases(old_config, **kwargs)
        finally:
            for patcher in getattr(self, '_flush_patches', []):
                patcher.stop()
