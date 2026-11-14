from .session import login
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking
from equipment.models import Category, Equipment


class ApplicationSmokeTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name="Приборы", slug="devices")
        self.equipment = Equipment.objects.create(
            name="Плата", inventory_number="smoke-1", category=category,
        )
        self.user = get_user_model().objects.create_user(email="smoke@example.test")

    def test_public_pages_and_login_redirects(self):
        for path in ("/equipment/", f"/equipment/{self.equipment.pk}/", "/accounts/login/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        for path in ("/accounts/profile/", "/bookings/my/", "/csv-import/upload/", "/admin/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 302)

    def test_session_pages_and_postgres_booking_constraint(self):
        login(self.client, self.user)
        for path in ("/accounts/profile/", "/bookings/my/", "/bookings/create/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
        today = timezone.localdate()
        booking = Booking.objects.create(
            user=self.user, equipment=self.equipment, start_date=today, end_date=today,
        )
        self.assertIsNotNone(booking.pk)
        # bulk_create обходит model.clean: пересечение должна отвергнуть сама БД.
        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError), transaction.atomic():
            Booking.objects.bulk_create([Booking(
                user=self.user, equipment=self.equipment, start_date=today, end_date=today,
            )])

    def test_health_requires_working_database(self):
        from unittest.mock import patch
        from django.db.utils import OperationalError
        self.assertEqual(self.client.get('/health/').json(), {'status': 'ok'})
        with patch('config.urls.connection.cursor', side_effect=OperationalError):
            response = self.client.get('/health/')
        self.assertEqual(response.status_code, 503)
