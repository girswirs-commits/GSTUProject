from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from bookings.models import AuditEvent, LoanJournal
from bookings.services import create_booking, transition_booking
from equipment.models import Category, Equipment, EquipmentRequest, InventoryBatch
from equipment.services import create_request, resolve_request
from notifications.tasks import expire_no_show_bookings, block_overdue_users
from .session import login


class FullSiteFlowsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email='student@example.test', group_name='IT-31')
        self.admin = get_user_model().objects.create_user(email='admin@example.test', role='admin')
        self.category = Category.objects.create(name='Приборы')
        self.eq = Equipment.objects.create(category=self.category, name='Arduino', serial_num='UNO-001')
        self.start = timezone.now() + timedelta(hours=1)
        self.end = self.start + timedelta(hours=2)

    def reserve(self):
        return create_booking(actor=self.user, equipment_id=self.eq.pk, start_time=self.start, due_time=self.end)

    def post(self, url, payload):
        return self.client.post(url, payload, content_type='application/json')

    def test_catalog_search_category_status_and_physical_identity(self):
        other = Equipment.objects.create(category=self.category, name='Arduino', serial_num='UNO-002', status='blacklist', condition='broken')
        self.assertEqual(len(self.client.get('/api/equipment/').json()), 2)
        data = self.client.get('/api/equipment/?search=UNO-001').json()
        self.assertEqual([x['id'] for x in data], [self.eq.pk])
        self.assertEqual(len(self.client.get(f'/api/equipment/?category_id={self.category.pk}').json()), 2)
        self.assertEqual([x['id'] for x in self.client.get('/api/equipment/?status=blacklist').json()], [other.pk])
        self.assertEqual(self.client.get('/api/equipment/?category_id=bad').status_code, 400)

    def test_future_reservation_is_not_current_occupancy_and_overdue_remains_visible(self):
        loan = self.reserve()
        url = f'/api/equipment/{self.eq.pk}/'
        self.assertTrue(self.client.get(url).json()['is_available'])
        transition_booking(loan.pk, actor=self.admin, action='issue')
        LoanJournal.objects.filter(pk=loan.pk).update(due_time=timezone.now() - timedelta(minutes=1), start_time=timezone.now() - timedelta(hours=1))
        block_overdue_users()
        data = self.client.get(url).json()
        self.assertEqual(data['occupancy'], 'issued')
        self.assertFalse(data['is_available'])
        self.assertEqual(data['reserved_intervals'][0]['status'], 'overdue')
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.condition, 'ok')
        transition_booking(loan.pk, actor=self.admin, action='return')
        self.assertTrue(self.client.get(url).json()['is_available'])

    def test_request_visibility_creation_and_admin_resolution(self):
        login(self.client, self.user)
        response = self.post('/api/requests/', {'request_type': 'repair', 'equipment_id': self.eq.pk, 'description': 'Не работает'})
        self.assertEqual(response.status_code, 201)
        pk = response.json()['request']['id']
        other = get_user_model().objects.create_user(email='other@example.test')
        create_request(actor=other, request_type='new', requested_item_name='Осциллограф', description='Для занятий')
        own_requests = self.client.get('/api/requests/').json()
        self.assertEqual(len(own_requests), 1)
        self.assertEqual(own_requests[0]['user_id'], str(self.user.pk))
        self.assertEqual(self.post(f'/api/requests/{pk}/resolve/', {'status': 'approved'}).status_code, 403)
        login(self.client, self.admin)
        all_requests = self.client.get('/api/requests/').json()
        self.assertEqual(len(all_requests), 2)
        self.assertEqual({item['user_id'] for item in all_requests}, {str(self.user.pk), str(other.pk)})
        for state in ('approved', 'in_progress', 'completed'):
            self.assertEqual(self.post(f'/api/requests/{pk}/resolve/', {'status': state, 'admin_comment': 'Обработано'}).status_code, 200)
            self.eq.refresh_from_db()
            self.assertEqual(self.eq.status, 'available' if state == 'completed' else 'repair')
        self.assertEqual(self.post(f'/api/requests/{pk}/resolve/', {'status': 'failed'}).status_code, 400)
        self.assertEqual(AuditEvent.objects.filter(request_id=pk).count(), 4)

    def test_pending_rejected_request_cannot_repair_or_unblacklist_equipment(self):
        req = create_request(actor=self.user, request_type='repair', equipment_id=self.eq.pk, description='Диагностика')
        self.eq.status, self.eq.condition = 'blacklist', 'broken'
        self.eq.save()
        resolve_request(req.pk, actor=self.admin, status='rejected')
        self.eq.refresh_from_db()
        self.assertEqual((self.eq.status, self.eq.condition), ('blacklist', 'broken'))

    def test_multiple_repairs_and_failed_or_lost_equipment(self):
        first = create_request(actor=self.user, request_type='repair', equipment_id=self.eq.pk, description='Первая')
        second = create_request(actor=self.user, request_type='repair', equipment_id=self.eq.pk, description='Вторая')
        for req in (first, second):
            resolve_request(req.pk, actor=self.admin, status='approved')
        resolve_request(first.pk, actor=self.admin, status='completed')
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, 'repair')
        resolve_request(second.pk, actor=self.admin, status='failed')
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, 'blacklist')
        self.eq.condition = 'lost'
        self.eq.save()
        req = EquipmentRequest.objects.create(user=self.user, request_type='repair', equipment=self.eq, description='Ранее поданная заявка')
        resolve_request(req.pk, actor=self.admin, status='approved')
        resolve_request(req.pk, actor=self.admin, status='completed')
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.condition, 'lost')

    def test_invalid_request_json_and_boolean_do_not_mutate(self):
        login(self.client, self.user)
        for payload in ({'request_type': []}, {'request_type': 'new', 'description': None}, {'request_type': 'new', 'description': 'x', 'requested_item_name': []}):
            self.assertEqual(self.post('/api/requests/', payload).status_code, 400)
        login(self.client, self.admin)
        self.assertEqual(self.post(f'/api/manage/users/{self.user.pk}/block/', {'is_blocked': 'false'}).status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_blocked)

    def test_local_midnight_and_scheduler_idempotence_restore_batch_stock(self):
        # В Минске уже 17 ноября, тогда как UTC ещё 16 ноября.
        now = datetime(2026, 11, 16, 22, 30, tzinfo=dt_timezone.utc)
        batch = InventoryBatch.objects.create(category=self.category, name='Методички', total_quantity=2, available_quantity=2)
        with patch('django.utils.timezone.now', return_value=now):
            start = datetime(2026, 11, 16, 21, 10, tzinfo=dt_timezone.utc)
            loan = create_booking(actor=self.user, inventory_batch_id=batch.pk, quantity=2, start_time=start, due_time=start + timedelta(hours=2))
            self.assertEqual(str(loan.start_date), '2026-11-17')
            expire_no_show_bookings()
            loan.refresh_from_db()
            self.assertEqual(loan.status, 'reserved')
        with patch('django.utils.timezone.now', return_value=now + timedelta(days=1)):
            expire_no_show_bookings()
            expire_no_show_bookings()
        batch.refresh_from_db()
        self.assertEqual(batch.available_quantity, 2)
        self.assertEqual(AuditEvent.objects.filter(loan=loan, action='auto_cancel').count(), 1)

    def test_admin_events_stats_and_block_history(self):
        self.reserve()
        login(self.client, self.user)
        self.assertEqual(self.client.get('/api/manage/events/').status_code, 403)
        login(self.client, self.admin)
        for value in (True, False):
            self.assertEqual(self.post(f'/api/manage/users/{self.user.pk}/block/', {'is_blocked': value, 'blocked_reason': 'Причина'}).status_code, 200)
        data = self.client.get('/api/manage/stats/').json()
        self.assertEqual(data['counters']['active_bookings'], 1)
        self.assertEqual(data['groups'][0]['total_bookings'], 1)
        self.assertEqual(len(self.client.get('/api/manage/events/').json()), 3)
        self.assertEqual(self.client.get('/api/manage/events/?action=block').json()[0]['actor']['id'], str(self.admin.pk))

    def test_decommissioned_and_lost_equipment_repair_requests_are_rejected(self):
        login(self.client, self.user)
        for status, condition in (('blacklist', 'broken'), ('available', 'lost')):
            self.eq.status, self.eq.condition = status, condition
            self.eq.save()
            self.assertEqual(self.post('/api/requests/', {'request_type': 'repair', 'equipment_id': self.eq.pk, 'description': 'Ремонт'}).status_code, 400)
        self.assertFalse(EquipmentRequest.objects.exists())
