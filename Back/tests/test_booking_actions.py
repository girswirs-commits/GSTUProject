from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connections, transaction
from django.db.models.deletion import RestrictedError
from django.test import Client, TestCase
from django.utils import timezone

from bookings.models import AuditEvent, LoanJournal
from bookings.services import create_booking, transition_booking
from equipment.models import Category, Equipment, InventoryBatch
from .session import login
from django.test import TransactionTestCase


class BookingFixtures:
    def setUp(self):
        self.owner = get_user_model().objects.create_user(email='owner@example.test')
        self.other = get_user_model().objects.create_user(email='other@example.test')
        self.admin = get_user_model().objects.create_user(email='admin@example.test', role='admin')
        self.category = Category.objects.create(name='Приборы')
        self.equipment = Equipment.objects.create(name='Плата', serial_num='actions-1', category=self.category)
        self.start = timezone.now() + timedelta(hours=1)
        self.end = self.start + timedelta(hours=2)

    def reserve(self, **extra):
        args = dict(actor=self.owner, equipment_id=self.equipment.pk, start_time=self.start, due_time=self.end)
        args.update(extra)
        return create_booking(**args)

    def post(self, path, payload=None):
        return self.client.post(path, payload or {}, content_type='application/json')


class BookingActionTests(BookingFixtures, TestCase):
    def test_blocked_owner_can_cancel_and_admin_can_accept_return(self):
        loan = self.reserve()
        self.owner.is_blocked = True
        self.owner.save()
        login(self.client, self.owner)
        self.assertEqual(self.post(f'/api/bookings/{loan.pk}/cancel/').status_code, 200)
        self.owner.is_blocked = False
        self.owner.save()
        loan = self.reserve()
        transition_booking(loan.pk, actor=self.admin, action='issue')
        self.owner.is_blocked = True
        self.owner.save()
        login(self.client, self.admin)
        self.assertEqual(self.post(f'/api/manage/loans/{loan.pk}/return/').status_code, 200)
        loan.refresh_from_db()
        self.assertEqual(loan.status, 'returned')

    def test_foreign_user_cannot_cancel_or_issue(self):
        loan = self.reserve()
        login(self.client, self.other)
        self.assertEqual(self.post(f'/api/bookings/{loan.pk}/cancel/').status_code, 403)
        self.assertEqual(self.post(f'/api/manage/loans/{loan.pk}/issue/').status_code, 403)
        loan.refresh_from_db()
        self.assertEqual(loan.status, 'reserved')

    def test_future_nonoverlap_reservations_and_single_physical_issue(self):
        first = self.reserve()
        second = self.reserve(actor=self.other, start_time=self.end + timedelta(hours=1), due_time=self.end + timedelta(hours=2))
        transition_booking(first.pk, actor=self.admin, action='issue')
        with self.assertRaisesMessage(ValidationError, 'уже выдан'):
            transition_booking(second.pk, actor=self.admin, action='issue')
        transition_booking(first.pk, actor=self.admin, action='return')
        transition_booking(second.pk, actor=self.admin, action='issue')
        self.assertEqual(list(AuditEvent.objects.filter(loan=first).values_list('action', flat=True)), ['created', 'issue', 'return'])
        self.assertEqual(AuditEvent.objects.get(loan=first, action='issue').actor, self.admin)

    def test_database_prevents_two_nonoverlapping_physical_issues(self):
        first = self.reserve()
        second = self.reserve(actor=self.other, start_time=self.end + timedelta(hours=1), due_time=self.end + timedelta(hours=2))
        transition_booking(first.pk, actor=self.admin, action='issue')
        with self.assertRaises(IntegrityError), transaction.atomic():
            LoanJournal.objects.filter(pk=second.pk).update(status='overdue')

    def test_transition_and_event_rollback_together(self):
        loan = self.reserve()
        with patch('bookings.services.event', side_effect=RuntimeError('audit unavailable')):
            with self.assertRaises(RuntimeError):
                transition_booking(loan.pk, actor=self.admin, action='issue')
        loan.refresh_from_db()
        self.assertEqual(loan.status, 'reserved')
        self.assertIsNone(loan.actual_issued_at)

    def test_history_prevents_deleting_owner_item_or_loan(self):
        loan = self.reserve()
        for obj in (self.owner, self.equipment, loan):
            with self.assertRaises(RestrictedError):
                obj.delete()

    def test_json_types_and_conditions_are_validated_before_mutation(self):
        login(self.client, self.owner)
        valid = {'equipment_id': self.equipment.pk, 'start_time': self.start.isoformat(), 'due_time': self.end.isoformat()}
        for quantity in (None, True, '2', 1.5, {}, [], -1, 2):
            response = self.post('/api/bookings/', {**valid, 'quantity': quantity})
            self.assertEqual(response.status_code, 400, response.content)
        for body in ('null', '[]', '"value"', '{'):
            self.assertEqual(self.client.post('/api/bookings/', body, content_type='application/json').status_code, 400)
        loan = self.reserve()
        login(self.client, self.admin)
        for value in ('invalid', [], {}):
            self.assertEqual(self.post(f'/api/manage/loans/{loan.pk}/issue/', {'condition_on_issue': value}).status_code, 400)
        self.assertEqual(self.client.post(f'/api/manage/loans/{loan.pk}/issue/', '{', content_type='application/json').status_code, 400)
        loan.refresh_from_db()
        self.assertEqual(loan.status, 'reserved')

    def test_get_and_csrf_cannot_mutate(self):
        loan = self.reserve()
        client = Client(enforce_csrf_checks=True)
        login(client, self.admin)
        url = f'/api/manage/loans/{loan.pk}/issue/'
        self.assertEqual(client.get(url).status_code, 405)
        denied = client.post(url)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()['error'], 'Forbidden')
        token = client.get('/api/auth/csrf/').json()['csrf_token']
        self.assertEqual(client.post(url, '{}', content_type='application/json', HTTP_X_CSRFTOKEN=token).status_code, 200)
        self.assertEqual(client.post(url, '{}', content_type='application/json', HTTP_X_CSRFTOKEN=token).status_code, 400)

    def test_batch_reserve_cancel_and_return_preserve_stock(self):
        batch = InventoryBatch.objects.create(name='Методички', category=self.category, total_quantity=5, available_quantity=5)
        loan = self.reserve(equipment_id=None, inventory_batch_id=batch.pk, quantity=3)
        batch.refresh_from_db()
        self.assertEqual(batch.available_quantity, 2)
        transition_booking(loan.pk, actor=self.admin, action='issue')
        transition_booking(loan.pk, actor=self.admin, action='return')
        batch.refresh_from_db()
        self.assertEqual(batch.available_quantity, 5)
        with self.assertRaises(ValidationError):
            transition_booking(loan.pk, actor=self.admin, action='return')
        second = self.reserve(equipment_id=None, inventory_batch_id=batch.pk, quantity=5)
        transition_booking(second.pk, actor=self.owner, action='cancel')
        batch.refresh_from_db()
        self.assertEqual(batch.available_quantity, 5)

    def test_date_only_is_same_local_day_and_duration_limits_are_preserved(self):
        from api.views_bookings import _parse_datetime
        today = str(timezone.localdate())
        start, end = _parse_datetime(today), _parse_datetime(today, is_end=True)
        self.assertEqual(timezone.localtime(start).hour, 9)
        self.assertEqual(timezone.localtime(end).hour, 18)
        with self.assertRaises(ValidationError):
            self.reserve(start_time=start, due_time=end + timedelta(days=3))
        loan = self.reserve(actor=self.admin, start_time=start, due_time=end + timedelta(days=13))
        self.assertIsNotNone(loan.pk)
        with self.assertRaises(ValidationError):
            self.reserve(actor=self.admin, start_time=start, due_time=end + timedelta(days=14))

    def test_repair_and_blocked_owner_prevent_issue_but_not_cancel(self):
        loan = self.reserve()
        self.equipment.status, self.equipment.condition = 'repair', 'broken'
        self.equipment.save()
        with self.assertRaises(ValidationError):
            transition_booking(loan.pk, actor=self.admin, action='issue')
        self.equipment.status, self.equipment.condition = 'available', 'ok'
        self.equipment.save()
        self.owner.is_blocked = True
        self.owner.save()
        with self.assertRaises(ValidationError):
            transition_booking(loan.pk, actor=self.admin, action='issue')
        transition_booking(loan.pk, actor=self.owner, action='cancel')

    def test_both_item_ids_are_rejected_and_damage_is_preserved(self):
        batch = InventoryBatch.objects.create(category=self.category, name='Книги')
        with self.assertRaises(ValidationError):
            self.reserve(inventory_batch_id=batch.pk)
        loan = self.reserve()
        transition_booking(loan.pk, actor=self.admin, action='issue')
        transition_booking(loan.pk, actor=self.admin, action='return', condition='broken')
        self.equipment.refresh_from_db()
        self.assertEqual((self.equipment.status, self.equipment.condition), ('repair', 'broken'))

    def test_expired_today_booking_rejected_without_reserving_item_or_batch(self):
        now = timezone.make_aware(datetime(2026, 11, 16, 22, 31))
        batch = InventoryBatch.objects.create(category=self.category, name='Методички', total_quantity=2, available_quantity=2)
        login(self.client, self.owner)
        with patch('django.utils.timezone.now', return_value=now):
            for item in ({'equipment_id': self.equipment.pk}, {'inventory_batch_id': batch.pk, 'quantity': 2}):
                for due in ('2026-11-16', now.isoformat()):
                    response = self.post('/api/bookings/', {**item, 'start_time': '2026-11-16', 'due_time': due})
                    self.assertEqual(response.status_code, 400)
                    self.assertIn('Срок возврата', response.json()['detail'])
        batch.refresh_from_db()
        self.assertEqual(batch.available_quantity, 2)
        self.assertFalse(LoanJournal.objects.exists())
        self.assertFalse(AuditEvent.objects.exists())

    def test_today_start_in_past_allowed_when_due_time_is_future(self):
        now = timezone.make_aware(datetime(2026, 11, 16, 22, 31))
        login(self.client, self.owner)
        with patch('django.utils.timezone.now', return_value=now):
            response = self.post('/api/bookings/', {'equipment_id': self.equipment.pk,
                                                   'start_time': '2026-11-16',
                                                   'due_time': (now + timedelta(minutes=1)).isoformat()})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(LoanJournal.objects.count(), 1)
        self.assertEqual(AuditEvent.objects.count(), 1)


class BookingRaceTests(BookingFixtures, TransactionTestCase):
    def race(self, actions):
        barrier = Barrier(len(actions))
        def run(action):
            try:
                barrier.wait(timeout=5)
                action()
                return 'ok'
            except ValidationError:
                return 'rejected'
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            futures = [pool.submit(run, action) for action in actions]
            return [f.result(timeout=15) for f in futures]

    def test_user_limit_serializes_reservations_on_different_equipment(self):
        items = [Equipment.objects.create(category=self.category, name='Плата', serial_num=f'race-{i}') for i in range(3)]
        result = self.race([lambda eq=eq: self.reserve(equipment_id=eq.pk) for eq in items])
        self.assertEqual(result.count('ok'), 2)
        self.assertEqual(LoanJournal.objects.count(), 2)
        self.assertEqual(AuditEvent.objects.count(), 2)

    def test_two_owners_cannot_reserve_last_batch_stock(self):
        batch = InventoryBatch.objects.create(category=self.category, name='Книги', total_quantity=1, available_quantity=1)
        result = self.race([lambda user=user: self.reserve(actor=user, equipment_id=None, inventory_batch_id=batch.pk) for user in (self.owner, self.other)])
        self.assertEqual(result.count('ok'), 1)
        batch.refresh_from_db()
        self.assertEqual(batch.available_quantity, 0)

    def test_simultaneous_nonoverlapping_issue_only_succeeds_once(self):
        one = self.reserve()
        two = self.reserve(actor=self.other, start_time=self.end + timedelta(hours=1), due_time=self.end + timedelta(hours=2))
        result = self.race([lambda pk=loan.pk: transition_booking(pk, actor=self.admin, action='issue') for loan in (one, two)])
        self.assertEqual(result.count('ok'), 1)
        self.assertEqual(LoanJournal.objects.filter(status='issued').count(), 1)

    def test_concurrent_batch_returns_do_not_lose_stock(self):
        batch = InventoryBatch.objects.create(category=self.category, name='Книги', total_quantity=2, available_quantity=2)
        loans = [self.reserve(actor=user, equipment_id=None, inventory_batch_id=batch.pk) for user in (self.owner, self.other)]
        for loan in loans:
            transition_booking(loan.pk, actor=self.admin, action='issue')
        result = self.race([lambda pk=loan.pk: transition_booking(pk, actor=self.admin, action='return') for loan in loans])
        self.assertEqual(result, ['ok', 'ok'])
        batch.refresh_from_db()
        self.assertEqual(batch.available_quantity, 2)

    def test_admins_issuing_each_others_loans_do_not_deadlock_on_audit_fk(self):
        second_admin = get_user_model().objects.create_user(email='admin2@example.test', role='admin')
        second_eq = Equipment.objects.create(category=self.category, name='Плата 2', serial_num='cross-issue')
        one = self.reserve(actor=self.admin)
        two = self.reserve(actor=second_admin, equipment_id=second_eq.pk)
        result = self.race([lambda: transition_booking(one.pk, actor=second_admin, action='issue'),
                            lambda: transition_booking(two.pk, actor=self.admin, action='issue')])
        self.assertEqual(result, ['ok', 'ok'])
