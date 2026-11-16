import datetime
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings.models import Booking, LoanJournal
from equipment.models import Category, Equipment, InventoryBatch, EquipmentRequest
from notifications.tasks import expire_no_show_bookings, block_overdue_users
from .session import login

User = get_user_model()


class EquipmentCatalogTests(TestCase):
    def setUp(self):
        self.cat1 = Category.objects.create(name="Микроконтроллеры", slug="mcu")
        self.cat2 = Category.objects.create(name="Измерительные приборы", slug="instruments")

        self.eq1 = Equipment.objects.create(
            name="Arduino Uno R3",
            inventory_number="MCU-01",
            category=self.cat1,
            status="available",
            condition="ok"
        )
        self.eq2 = Equipment.objects.create(
            name="Korad KA3005D",
            inventory_number="INS-01",
            category=self.cat2,
            status="reserved",
            condition="ok"
        )
        self.eq3 = Equipment.objects.create(
            name="Rigol DS1054Z",
            inventory_number="INS-02",
            category=self.cat2,
            status="repair",
            condition="broken"
        )
        self.batch = InventoryBatch.objects.create(
            category=self.cat1,
            name="Методичка по схемотехнике",
            total_quantity=10,
            available_quantity=8
        )
        self.user = User.objects.create_user(email="student@gstu.by")

    def test_catalog_listing_and_search(self):
        # 1. Общий список
        resp = self.client.get("/equipment/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Arduino Uno R3")
        self.assertContains(resp, "Korad KA3005D")

        # 2. Поиск по названию
        resp = self.client.get("/equipment/?q=Korad")
        self.assertContains(resp, "Korad KA3005D")
        self.assertNotContains(resp, "Arduino Uno R3")

        # 3. Фильтр по категории
        resp = self.client.get(f"/equipment/?category={self.cat1.id}")
        self.assertContains(resp, "Arduino Uno R3")
        self.assertNotContains(resp, "Korad KA3005D")

        # 4. Фильтр по статусу
        resp = self.client.get("/equipment/?status=available")
        self.assertContains(resp, "Arduino Uno R3")
        self.assertNotContains(resp, "Korad KA3005D")

        resp = self.client.get("/equipment/?status=maintenance")  # legacy alias for repair
        self.assertContains(resp, "Rigol DS1054Z")
        self.assertNotContains(resp, "Arduino Uno R3")

    def test_equipment_detail_view_with_active_bookings(self):
        today = timezone.localdate()
        Booking.objects.create(
            user=self.user,
            equipment=self.eq1,
            start_date=today,
            end_date=today + datetime.timedelta(days=1),
            status="reserved"
        )
        self.eq1.status = "reserved"
        self.eq1.save()
        resp = self.client.get(f"/equipment/{self.eq1.id}/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Arduino Uno R3")
        self.assertContains(resp, "График текущей и предстоящей занятости")
        self.assertContains(resp, "Забронировано")


class EquipmentRequestsTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="Инструменты", slug="tools")
        self.eq = Equipment.objects.create(
            name="Паяльная станция",
            inventory_number="TOOL-01",
            category=self.cat,
            status="available",
            condition="ok"
        )
        self.student = User.objects.create_user(email="stud@gstu.by")
        self.admin = User.objects.create_user(email="admin@gstu.by")
        self.admin.profile.role = "admin"
        self.admin.profile.save()

    def test_requests_list_regular_user_vs_admin(self):
        req1 = EquipmentRequest.objects.create(
            request_type="new",
            requested_item_name="Осциллограф",
            user=self.student,
            description="Нужен для диплома",
            status="pending"
        )
        req2 = EquipmentRequest.objects.create(
            request_type="repair",
            equipment=self.eq,
            user=self.admin,
            description="Сгорел предохранитель",
            status="pending"
        )

        # Студент видит только свою заявку
        login(self.client, self.student)
        resp = self.client.get("/equipment/requests/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Осциллограф")
        self.assertNotContains(resp, "Сгорел предохранитель")

        # Админ видит обе заявки
        login(self.client, self.admin)
        resp = self.client.get("/equipment/requests/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Осциллограф")
        self.assertContains(resp, "Сгорел предохранитель")

    def test_create_repair_request_success(self):
        login(self.client, self.student)
        resp = self.client.post("/equipment/requests/new/", {
            "request_type": "repair",
            "equipment": self.eq.id,
            "description": "Поврежден кабель питания",
        })
        self.assertEqual(resp.status_code, 302)
        req = EquipmentRequest.objects.filter(user=self.student).first()
        self.assertIsNotNone(req)
        self.assertEqual(req.request_type, "repair")
        self.assertEqual(req.equipment, self.eq)

    def test_create_new_purchase_request_success(self):
        login(self.client, self.student)
        resp = self.client.post("/equipment/requests/new/", {
            "request_type": "new",
            "requested_item_name": "Логический анализатор 16ch",
            "description": "Для изучения протоколов I2C/SPI",
        })
        self.assertEqual(resp.status_code, 302)
        req = EquipmentRequest.objects.filter(requested_item_name="Логический анализатор 16ch").first()
        self.assertIsNotNone(req)
        self.assertEqual(req.user, self.student)

    def test_admin_update_request_status(self):
        req = EquipmentRequest.objects.create(
            request_type="new",
            requested_item_name="Raspberry Pi 5",
            user=self.student,
            description="Для стенда",
            status="pending"
        )
        login(self.client, self.admin)
        resp = self.client.post(f"/equipment/requests/{req.id}/status/", {
            "status": "approved"
        })
        self.assertEqual(resp.status_code, 302)
        req.refresh_from_db()
        self.assertEqual(req.status, "approved")
        self.assertEqual(req.resolved_by, self.admin)


class BookingsWorkflowTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="Оборудование", slug="lab")
        self.eq = Equipment.objects.create(
            name="Генератор сигналов",
            inventory_number="GEN-01",
            category=self.cat,
            status="available",
            condition="ok"
        )
        self.batch = InventoryBatch.objects.create(
            category=self.cat,
            name="Методичка ЛР №1",
            total_quantity=5,
            available_quantity=5
        )
        self.student = User.objects.create_user(email="alex@gstu.by")
        self.admin = User.objects.create_user(email="head@gstu.by")
        self.admin.profile.role = "admin"
        self.admin.profile.save()

    def test_booking_creation_and_equipment_status_sync(self):
        login(self.client, self.student)
        today = timezone.localdate()
        resp = self.client.post("/bookings/create/", {
            "equipment": self.eq.id,
            "start_date": today.strftime("%Y-%m-%d"),
            "end_date": (today + datetime.timedelta(days=1)).strftime("%Y-%m-%d"),
            "quantity": 1,
        })
        self.assertEqual(resp.status_code, 302)
        booking = Booking.objects.filter(equipment=self.eq).first()
        self.assertIsNotNone(booking)
        self.assertEqual(booking.status, "reserved")

        # Статус оборудования переходит в 'reserved'
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, "reserved")

    def test_admin_issue_and_return_workflow(self):
        today = timezone.localdate()
        booking = Booking.objects.create(
            user=self.student,
            equipment=self.eq,
            start_date=today,
            end_date=today + datetime.timedelta(days=1),
            status="reserved"
        )
        self.eq.status = "reserved"
        self.eq.save()

        login(self.client, self.admin)

        # Выдать на руки
        resp = self.client.post(f"/bookings/{booking.id}/action/issue/")
        self.assertEqual(resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "issued")
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, "issued")

        # Принять возврат
        resp = self.client.post(f"/bookings/{booking.id}/action/return/")
        self.assertEqual(resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "returned")
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, "available")

    def test_admin_return_overdue_booking(self):
        today = timezone.localdate()
        booking = Booking.objects.create(
            user=self.student,
            equipment=self.eq,
            start_date=today,
            end_date=today + datetime.timedelta(days=1),
            status="overdue"
        )
        self.eq.status = "issued"
        self.eq.save()

        login(self.client, self.admin)
        resp = self.client.post(f"/bookings/{booking.id}/action/return/")
        self.assertEqual(resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "returned")
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, "available")

    def test_cancel_booking_resets_equipment_status(self):
        today = timezone.localdate()
        booking = Booking.objects.create(
            user=self.student,
            equipment=self.eq,
            start_date=today,
            end_date=today + datetime.timedelta(days=1),
            status="reserved"
        )
        self.eq.status = "reserved"
        self.eq.save()

        login(self.client, self.student)
        resp = self.client.post(f"/bookings/{booking.id}/cancel/")
        self.assertEqual(resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "cancelled")
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, "available")

    def test_scheduler_tasks(self):
        today = timezone.localdate()
        # 1. Невостребованная бронь: создаем нормальную бронь, затем переносим дату в прошлое через update
        no_show = Booking.objects.create(
            user=self.student,
            equipment=self.eq,
            start_date=today,
            end_date=today + datetime.timedelta(days=1),
            status="reserved"
        )
        self.eq.status = "reserved"
        self.eq.save()

        past_dt = timezone.now() - datetime.timedelta(days=3)
        Booking.objects.filter(pk=no_show.pk).update(
            start_time=past_dt,
            due_time=past_dt + datetime.timedelta(hours=4)
        )

        expire_no_show_bookings()
        no_show.refresh_from_db()
        self.assertEqual(no_show.status, "cancelled")
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, "available")

        # 2. Просроченная выдача
        overdue_loan = Booking.objects.create(
            user=self.student,
            equipment=self.eq,
            start_date=today,
            end_date=today + datetime.timedelta(days=1),
            status="issued"
        )
        Booking.objects.filter(pk=overdue_loan.pk).update(
            start_time=past_dt,
            due_time=past_dt + datetime.timedelta(hours=2)
        )
        block_overdue_users()
        overdue_loan.refresh_from_db()
        self.assertEqual(overdue_loan.status, "overdue")
        self.student.refresh_from_db()
        self.assertTrue(self.student.is_blocked)
