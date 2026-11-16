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
