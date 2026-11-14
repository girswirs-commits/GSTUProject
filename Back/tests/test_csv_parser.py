from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from csv_import.parsers import parse_and_validate_csv
from csv_import.services import import_users_from_csv


class CSVParserTests(TestCase):
    def parse(self, text):
        return parse_and_validate_csv(BytesIO(text.encode('utf-8')))

    def test_normalizes_headers_email_and_accepts_semicolon_bom(self):
        rows, errors = self.parse('\ufeffEmail;first_name;last_name;role;group_name\n TEST@EXAMPLE.TEST ;Иван;Иванов;user;ИТ-31\n')
        self.assertFalse(errors)
        self.assertEqual(rows[0]['email'], 'test@example.test')

    def test_rejects_partial_extra_duplicate_and_privileged_rows(self):
        header = 'email,first_name,last_name,role\n'
        for data in ('one@example.test,Иван\n', 'one@example.test,Иван,Иванов,user,extra\n',
                     'one@example.test,Иван,Иванов,admin\n',
                     'ONE@example.test,Иван,Иванов,user\none@example.test,Пётр,Петров,user\n'):
            with self.subTest(data=data):
                rows, errors = self.parse(header + data)
                self.assertFalse(rows)
                self.assertTrue(errors)

    def test_rejects_password_column_duplicate_headers_and_empty_rows(self):
        for data in ('email,first_name,last_name,role,password\n',
                     'email,email,first_name,last_name,role\n',
                     'email,first_name,last_name,role\n'):
            self.assertTrue(self.parse(data)[1])

    def test_new_and_existing_users_have_unusable_password(self):
        data = b'email,first_name,last_name,role\none@example.test,Ivan,Ivanov,user\n'
        with patch('keycloak_sync.client.get_keycloak_admin', side_effect=RuntimeError):
            self.assertTrue(import_users_from_csv(BytesIO(data))['success'])
            user = get_user_model().objects.get()
            self.assertFalse(user.has_usable_password())
            self.assertTrue(import_users_from_csv(BytesIO(data))['success'])
            user.refresh_from_db()
            self.assertFalse(user.has_usable_password())
            self.assertEqual(get_user_model().objects.count(), 1)

    def test_csv_cannot_downgrade_existing_admin(self):
        user = get_user_model().objects.create_user(email='one@example.test')
        user.profile.role = 'admin'
        user.profile.save()
        report = import_users_from_csv(BytesIO(b'email,first_name,last_name,role\none@example.test,Ivan,Ivanov,user\n'))
        self.assertFalse(report['success'])
        user.profile.refresh_from_db()
        self.assertEqual(user.profile.role, 'admin')

    def test_limits_bytes_rows_and_lengths(self):
        with patch('csv_import.parsers.MAX_BYTES', 10):
            self.assertTrue(self.parse('x' * 11)[1])
        header = 'email,first_name,last_name,role\n'
        with patch('csv_import.parsers.MAX_ROWS', 1):
            self.assertTrue(self.parse(header+'one@example.test,Ivan,Ivanov,user\ntwo@example.test,Petr,Petrov,user\n')[1])
        self.assertTrue(self.parse(header+'one@example.test,'+'x'*151+',Ivanov,user\n')[1])
