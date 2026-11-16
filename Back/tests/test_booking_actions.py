from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone

from bookings.models import Booking
from equipment.models import Category, Equipment
from .session import login


class BookingActionTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(email='owner@example.test')
        self.other = get_user_model().objects.create_user(email='other@example.test')
        self.admin = get_user_model().objects.create_user(email='staff@example.test')
        self.admin.profile.role = 'admin'
        self.admin.profile.save()
        category = Category.objects.create(name='Приборы', slug='devices')
        equipment = Equipment.objects.create(name='Плата', inventory_number='actions-1', category=category)
        self.booking = Booking.objects.create(user=self.owner, equipment=equipment,
                                             start_date=timezone.localdate(), end_date=timezone.localdate())
        self.cancel = f'/bookings/{self.booking.pk}/cancel/'
        self.issue = f'/bookings/{self.booking.pk}/action/issue/'
        self.return_url = f'/bookings/{self.booking.pk}/action/return/'

    def status(self):
        self.booking.refresh_from_db()
        return self.booking.status

    def test_get_cannot_cancel_issue_or_return(self):
        login(self.client, self.admin)
        for url in (self.cancel, self.issue, self.return_url):
            self.assertEqual(self.client.get(url).status_code, 405)
            self.assertEqual(self.status(), 'reserved')

    def test_owner_can_cancel_after_being_blocked(self):
        self.owner.profile.is_blocked = True
        self.owner.profile.save()
        login(self.client, self.owner)
        self.assertEqual(self.client.post(self.cancel).status_code, 302)
        self.assertEqual(self.status(), 'cancelled')

    def test_foreign_user_cannot_cancel_or_issue(self):
        login(self.client, self.other)
        self.assertEqual(self.client.post(self.cancel).status_code, 404)
        self.assertEqual(self.client.post(self.issue).status_code, 403)
        self.assertEqual(self.status(), 'reserved')

    def test_return_requires_issue_and_can_accept_blocked_owners_equipment(self):
        login(self.client, self.admin)
        self.client.post(self.return_url)
        self.assertEqual(self.status(), 'reserved')
        self.client.post(self.issue)
        self.assertEqual(self.status(), 'issued')
        self.owner.profile.is_blocked = True
        self.owner.profile.save()
        self.client.post(self.return_url)
        self.assertEqual(self.status(), 'returned')
        self.client.post(self.issue)
        self.assertEqual(self.status(), 'returned')

    def test_return_accepts_overdue_booking(self):
        login(self.client, self.admin)
        self.client.post(self.issue)
        self.booking.status = 'overdue'
        self.booking.save(update_fields=['status'])
        self.assertEqual(self.status(), 'overdue')
        self.client.post(self.return_url)
        self.assertEqual(self.status(), 'returned')

    def test_post_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        login(client, self.admin)
        self.assertEqual(client.post(self.issue).status_code, 403)
        client.get('/bookings/manage/')
        response = client.post(self.issue, HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.status(), 'issued')

    def test_my_bookings_admin_actions_and_numbering(self):
        eq2 = Equipment.objects.create(
            name='Плата 2',
            inventory_number='actions-2',
            category=self.booking.equipment.category
        )
        # Создаем бронь от имени администратора
        b_admin = Booking.objects.create(
            user=self.admin,
            equipment=eq2,
            start_date=timezone.localdate(),
            end_date=timezone.localdate(),
            status='reserved'
        )
        login(self.client, self.admin)
        resp = self.client.get('/bookings/')
        self.assertEqual(resp.status_code, 200)
        # Проверяем, что отображается номер брони
        self.assertContains(resp, f'<td>{b_admin.id}</td>')
        # Проверяем, что для администратора доступны ОБА действия: "Выдать на руки" и "Отменить"
        self.assertContains(resp, 'Выдать на руки')
        self.assertContains(resp, 'Отменить')

        # Выдаем прибор с возвратом на страницу /bookings/
        resp_issue = self.client.post(
            f'/bookings/{b_admin.id}/action/issue/',
            {'next': '/bookings/'}
        )
        self.assertEqual(resp_issue.status_code, 302)
        self.assertEqual(resp_issue.url, '/bookings/')
        b_admin.refresh_from_db()
        self.assertEqual(b_admin.status, 'issued')

        # Проверяем, что после выдачи администратор видит действие "Принять возврат"
        resp_after = self.client.get('/bookings/')
        self.assertContains(resp_after, 'Принять возврат')

    def test_my_bookings_student_only_sees_cancel(self):
        login(self.client, self.owner)
        resp = self.client.get('/bookings/')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, f'<td>{self.booking.id}</td>')
        self.assertContains(resp, 'Отменить')
        self.assertNotContains(resp, 'Выдать на руки')
