"""Тесты используют заранее подготовленную Liquibase test-БД, а не ORM DDL."""
from django.db import connection
from django.test import TransactionTestCase


class SchemaTransactionTestCase(TransactionTestCase):
    def _fixture_teardown(self):
        # Django flush не включает unmanaged таблицы. Очищаем данные только test-БД.
        if not connection.settings_dict['NAME'].startswith('test_'):
            raise RuntimeError('Очистка разрешена только в test_ базе.')
        with connection.cursor() as cursor:
            cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='app' AND tablename NOT IN ('databasechangelog', 'databasechangeloglock')")
            tables = [connection.ops.quote_name('app') + '.' + connection.ops.quote_name(row[0]) for row in cursor.fetchall()]
            if tables:
                cursor.execute('TRUNCATE ' + ', '.join(tables) + ' RESTART IDENTITY CASCADE')
        super()._fixture_teardown()
