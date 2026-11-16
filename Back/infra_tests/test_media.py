import io
from unittest.mock import patch
from botocore.exceptions import ClientError
from PIL import Image
from pypdf import PdfWriter
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from accounts.models import User
from equipment.models import Category, Equipment
from equipment_media.models import EquipmentImage, EquipmentMediaState
from equipment_media.validation import validate_upload, InvalidUpload


def picture():
    data = io.BytesIO()
    Image.new('RGB', (4, 4), 'blue').save(data, 'PNG')
    return SimpleUploadedFile('camera.png', data.getvalue(), content_type='image/png')


@override_settings(ROOT_URLCONF='infra_tests.urls',
                   CSRF_FAILURE_VIEW='django.views.csrf.csrf_failure',
                   MIDDLEWARE=['django.contrib.sessions.middleware.SessionMiddleware',
                               'django.middleware.csrf.CsrfViewMiddleware',
                               'django.contrib.auth.middleware.AuthenticationMiddleware'])
class MediaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create(email='media-admin@example.test', role='admin')
        cls.user = User.objects.create(email='media-user@example.test', role='user')
        category = Category.objects.create(name='Media')
        cls.equipment = Equipment.objects.create(category=category, name='Camera', serial_num='MEDIA-1')

    def setUp(self):
        self.base = f'/api/equipment/{self.equipment.pk}/images/'
        self.objects = {}
        def put(key, data, mime):
            self.objects[key] = data
        self.patchers = [
            patch('equipment_media.storage.put', side_effect=put),
            patch('equipment_media.storage.read', side_effect=lambda key: self.objects[key]),
            patch('equipment_media.storage.delete', side_effect=lambda key: self.objects.pop(key, None)),
            patch('equipment_media.storage.url', side_effect=lambda key: f'https://storage.test/{key}' if key else None),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_real_upload_main_order_and_delete(self):
        self.client.force_login(self.admin)
        first = self.client.post(self.base, {'file': picture()})
        self.assertEqual(first.status_code, 201, first.content)
        self.assertTrue(first.json()['is_main'])
        second = self.client.post(self.base, {'file': picture()}).json()
        ordered = self.client.post(self.base + 'order/', {'image_ids': [second['id'], first.json()['id']]}, content_type='application/json')
        self.assertEqual(ordered.status_code, 200)
        self.assertEqual(ordered.json()[0]['id'], second['id'])
        main = self.client.post(self.base + f"{second['id']}/main/")
        self.assertTrue(main.json()['is_main'])
        self.assertEqual(self.client.delete(self.base + f"{second['id']}/").status_code, 204)
        self.assertEqual(len(self.objects), 1)
        self.assertTrue(self.client.get(self.base).json()[0]['is_main'])
        self.client.logout()
        self.assertEqual(self.client.get(self.base).status_code, 200)

    def test_roles_csrf_and_validation(self):
        self.assertEqual(self.client.post(self.base, {'file': picture()}).status_code, 401)
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(self.base, {'file': picture()}).status_code, 403)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.admin)
        self.assertEqual(strict.post(self.base, {'file': picture()}).status_code, 403)
        self.client.force_login(self.admin)
        invalid = SimpleUploadedFile('fake.png', b'<script>oops</script>', content_type='image/png')
        self.assertEqual(self.client.post(self.base, {'file': invalid}).status_code, 400)
        with override_settings(MEDIA_IMAGE_MAX_BYTES=10):
            self.assertEqual(self.client.post(self.base, {'file': picture()}).status_code, 400)
        self.assertEqual(EquipmentImage.objects.count(), 0)

    def test_s3_failure_keeps_metadata_and_main(self):
        self.client.force_login(self.admin)
        item = self.client.post(self.base, {'file': picture()}).json()
        state = EquipmentMediaState.objects.get(pk=self.equipment.pk)
        error = ClientError({'Error': {'Code': 'ServiceUnavailable', 'Message': 'temporary'}}, 'DeleteObject')
        with patch('equipment_media.storage.delete', side_effect=error):
            self.assertEqual(self.client.delete(self.base + f"{item['id']}/").status_code, 503)
        self.assertTrue(EquipmentImage.objects.filter(pk=item['id']).exists())
        self.assertEqual(EquipmentMediaState.objects.get(pk=state.pk).main_image_key, state.main_image_key)

    def test_pdf_and_invalid_pdf(self):
        self.client.force_login(self.admin)
        output = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.write(output)
        base = f'/api/equipment/{self.equipment.pk}/documents/'
        response = self.client.post(base, {'file': SimpleUploadedFile('manual.pdf', output.getvalue())})
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['content_type'], 'application/pdf')
        self.assertEqual(self.client.delete(base + f"{response.json()['id']}/").status_code, 204)
        with self.assertRaises(InvalidUpload):
            validate_upload(SimpleUploadedFile('bad.pdf', b'%PDF-1.7\ncorrupted'), document=True)
