from datetime import timedelta
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from accounts.models import User
from equipment.models import Category, Equipment


class SchemaGuaranteeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create(email='schema@example.test')
        category = Category.objects.create(name='Schema')
        self.item = Equipment.objects.create(category=category, name='Unit', serial_num='SCHEMA-1')

    def insert(self, status='issued', offset=0, quantity=1):
        start = timezone.now() + timedelta(days=offset)
        with connection.cursor() as cursor:
            cursor.execute('''INSERT INTO app.loan_journal
                (equipment_id,user_id,quantity,start_time,due_time,status)
                VALUES (%s,%s,%s,%s,%s,%s) RETURNING id''',
                [self.item.pk, self.user.pk, quantity, start, start + timedelta(days=1), status])
            return cursor.fetchone()[0]

    def test_second_physical_issue_rejected_even_for_nonoverlapping_dates(self):
        self.insert('overdue')
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.insert('issued', offset=10)
        self.insert('reserved', offset=10)

    def test_equipment_quantity_is_one(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.insert('reserved', quantity=2)

    def test_audit_history_prevents_deleting_loan_or_actor(self):
        loan = self.insert()
        with connection.cursor() as cursor:
            cursor.execute('''INSERT INTO app.audit_events
                (actor_id,loan_id,action,new_status) VALUES (%s,%s,'issue','issued')''', [self.user.pk, loan])
        with self.assertRaises(IntegrityError), transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('DELETE FROM app.loan_journal WHERE id=%s', [loan])


class UnmanagedFlushTests(TransactionTestCase):
    def test_first_transaction(self):
        self.assertEqual(User.objects.count(), 0)
        User.objects.create(email='flush-first@example.test')

    def test_second_transaction(self):
        self.assertEqual(User.objects.count(), 0)
        User.objects.create(email='flush-second@example.test')
