from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings.models import AuditEvent, LoanJournal
from bookings.services import create_booking, transition_booking
from equipment.models import Category, Equipment, EquipmentRequest, InventoryBatch
from notifications.tasks import block_overdue_users
from .session import login


class BackendTasksTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(email='student1@example.test', group_name='IT-31')
        self.admin = User.objects.create_user(email='admin1@example.test', role='admin')
        self.cat1 = Category.objects.create(name='Измерительные приборы')
        self.cat2 = Category.objects.create(name='Микроконтроллеры')
        self.eq1 = Equipment.objects.create(category=self.cat1, name='Arduino', serial_num='UNO-101')
        self.eq2 = Equipment.objects.create(category=self.cat1, name='Arduino', serial_num='UNO-102', status='repair')
        self.eq3 = Equipment.objects.create(category=self.cat2, name='STM32', serial_num='STM-201', status='blacklist')
        self.batch1 = InventoryBatch.objects.create(category=self.cat1, name='Методичка 1', total_quantity=5, available_quantity=5)
        self.batch2 = InventoryBatch.objects.create(category=self.cat2, name='Методичка 2', total_quantity=5, available_quantity=5)
        self.start = timezone.now() + timedelta(hours=1)
        self.end = self.start + timedelta(hours=2)

    def post(self, url, payload):
        return self.client.post(url, payload, content_type='application/json')

    def patch(self, url, payload):
        return self.client.patch(url, payload, content_type='application/json')

    def test_multi_filters_and_validation(self):
        res = self.client.get(f'/api/equipment/?category_id={self.cat1.pk},{self.cat2.pk}&status=available&status=blacklist')
        self.assertEqual(res.status_code, 200)
        self.assertEqual({item['id'] for item in res.json()}, {self.eq1.pk, self.eq3.pk})
        self.assertEqual(self.client.get('/api/equipment/?status=unknown').status_code, 400)
        self.assertEqual(self.client.get('/api/equipment/?category_id=1,bad').status_code, 400)

        batches = self.client.get(f'/api/batches/?category_id={self.cat1.pk}&category_id={self.cat2.pk}')
        self.assertEqual(batches.status_code, 200)
        self.assertEqual(len(batches.json()), 2)
        self.assertEqual(self.client.get('/api/batches/?category_id=0').status_code, 400)

        l1 = create_booking(actor=self.user, equipment_id=self.eq1.pk, start_time=self.start, due_time=self.end)
        transition_booking(l1.pk, actor=self.user, action='cancel')
        l2 = create_booking(actor=self.user, equipment_id=self.eq1.pk, start_time=self.start, due_time=self.end)

        login(self.client, self.user)
        my = self.client.get('/api/bookings/my/?status=cancelled,reserved')
        self.assertEqual(my.status_code, 200)
        self.assertEqual({x['id'] for x in my.json()}, {l1.pk, l2.pk})
        self.assertEqual(self.client.get('/api/bookings/my/?status=bad').status_code, 400)

        login(self.client, self.admin)
        loans = self.client.get('/api/manage/loans/?status=reserved&status=cancelled')
        self.assertEqual(loans.status_code, 200)
        self.assertEqual({x['id'] for x in loans.json()}, {l1.pk, l2.pk})
        self.assertEqual(self.client.get('/api/manage/loans/?status=bad').status_code, 400)

        EquipmentRequest.objects.create(user=self.user, request_type='new', requested_item_name='Паяльник', description='Нужен')
        EquipmentRequest.objects.create(user=self.user, request_type='repair', equipment=self.eq1, description='Сломался')
        reqs = self.client.get('/api/requests/?request_type=new,repair&status=pending')
        self.assertEqual(reqs.status_code, 200)
        self.assertEqual(len(reqs.json()), 2)
        self.assertEqual(self.client.get('/api/requests/?request_type=bad').status_code, 400)

    def test_equipment_instances_and_grouping(self):
        detail = self.client.get(f'/api/equipment/{self.eq1.pk}/')
        self.assertEqual(detail.status_code, 200)
        body = detail.json()
        self.assertEqual(body['instances_count'], 2)
        self.assertEqual(body['available_instances_count'], 1)
        self.assertEqual([x['serial_num'] for x in body['instances']], ['UNO-101', 'UNO-102'])

        grouped = self.client.get('/api/equipment/?group=1')
        self.assertEqual(grouped.status_code, 200)
        ids = {x['id'] for x in grouped.json()}
        self.assertEqual(ids, {self.eq1.pk, self.eq3.pk})
        arduino_item = next(x for x in grouped.json() if x['id'] == self.eq1.pk)
        self.assertEqual(arduino_item['instances_count'], 2)
        self.assertEqual(arduino_item['available_instances_count'], 1)

    def test_admin_equipment_crud_and_delete_protection(self):
        login(self.client, self.user)
        self.assertEqual(
            self.post('/api/manage/equipment/', {'name': 'Тест', 'serial_num': 'T-1', 'category_id': self.cat1.pk}).status_code,
            403,
        )

        login(self.client, self.admin)
        created = self.post('/api/manage/equipment/', {
            'name': 'Осциллограф',
            'serial_num': 'OSC-001',
            'category_id': self.cat1.pk,
        })
        self.assertEqual(created.status_code, 201)
        eq_id = created.json()['equipment']['id']

        dup = self.post('/api/manage/equipment/', {
            'name': 'Осциллограф',
            'serial_num': 'OSC-001',
            'category_id': self.cat1.pk,
        })
        self.assertEqual(dup.status_code, 400)

        bad_status = self.post('/api/manage/equipment/', {
            'name': 'Осциллограф 2',
            'serial_num': 'OSC-002',
            'category_id': self.cat1.pk,
            'status': 'reserved',
        })
        self.assertEqual(bad_status.status_code, 400)

        bad_combo_repair_ok = self.post('/api/manage/equipment/', {
            'name': 'Осциллограф 3',
            'serial_num': 'OSC-003',
            'category_id': self.cat1.pk,
            'status': 'repair',
            'condition': 'ok',
        })
        self.assertEqual(bad_combo_repair_ok.status_code, 400)

        bad_combo_avail_broken = self.post('/api/manage/equipment/', {
            'name': 'Осциллограф 4',
            'serial_num': 'OSC-004',
            'category_id': self.cat1.pk,
            'status': 'available',
            'condition': 'broken',
        })
        self.assertEqual(bad_combo_avail_broken.status_code, 400)

        updated = self.patch(f'/api/manage/equipment/{eq_id}/', {'status': 'repair', 'condition': 'broken'})
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()['equipment']['status'], 'repair')
        self.assertTrue(AuditEvent.objects.filter(action='equipment_updated', new_status='repair').exists())

        bad_patch_combo = self.patch(f'/api/manage/equipment/{eq_id}/', {'status': 'available'})
        self.assertEqual(bad_patch_combo.status_code, 400)

        deleted = self.client.delete(f'/api/manage/equipment/{eq_id}/')
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(Equipment.objects.filter(pk=eq_id).exists())

        create_booking(actor=self.user, equipment_id=self.eq1.pk, start_time=self.start, due_time=self.end)
        protected = self.client.delete(f'/api/manage/equipment/{self.eq1.pk}/')
        self.assertEqual(protected.status_code, 400)

    def test_blocked_user_booking_returns_structured_error(self):
        loan = create_booking(actor=self.user, equipment_id=self.eq1.pk, start_time=self.start, due_time=self.end)
        transition_booking(loan.pk, actor=self.admin, action='issue')
        LoanJournal.objects.filter(pk=loan.pk).update(
            start_time=timezone.now() - timedelta(days=3),
            due_time=timezone.now() - timedelta(days=2),
        )
        block_overdue_users()

        login(self.client, self.user)
        resp = self.post('/api/bookings/', {
            'equipment_id': self.eq1.pk,
            'start_time': self.start.isoformat(),
            'due_time': self.end.isoformat(),
        })
        self.assertEqual(resp.status_code, 400)
        payload = resp.json()
        self.assertEqual(payload['code'], 'USER_BLOCKED')
        self.assertEqual(len(payload['overdue_loans']), 1)
        self.assertEqual(payload['overdue_loans'][0]['booking_id'], loan.pk)
        self.assertEqual(payload['overdue_loans'][0]['serial_num'], 'UNO-101')
        self.assertGreaterEqual(payload['overdue_loans'][0]['overdue_days'], 2)

    def test_events_search_by_serial_and_group_and_context_fields(self):
        loan = create_booking(actor=self.user, equipment_id=self.eq1.pk, start_time=self.start, due_time=self.end)
        login(self.client, self.admin)

        by_serial = self.client.get('/api/manage/events/?search=UNO-101')
        self.assertEqual(by_serial.status_code, 200)
        items = by_serial.json()
        self.assertTrue(any(item['loan_id'] == loan.pk for item in items))
        match = next(item for item in items if item['loan_id'] == loan.pk)
        self.assertEqual(match['item_name'], 'Arduino')
        self.assertEqual(match['serial_num'], 'UNO-101')
        self.assertEqual(match['group_name'], 'IT-31')

        by_group = self.client.get('/api/manage/events/?search=IT-31')
        self.assertEqual(by_group.status_code, 200)
        self.assertTrue(any(item['loan_id'] == loan.pk for item in by_group.json()))

    def test_request_input_validation(self):
        login(self.client, self.user)
        too_long = self.post('/api/requests/', {
            'request_type': 'new',
            'requested_item_name': 'Мультиметр',
            'description': 'x' * 2001,
        })
        self.assertEqual(too_long.status_code, 400)

        bad_type = self.post('/api/requests/', {
            'request_type': 'other',
            'requested_item_name': 'Мультиметр',
            'description': 'Нужен для лабораторных',
        })
        self.assertEqual(bad_type.status_code, 400)
