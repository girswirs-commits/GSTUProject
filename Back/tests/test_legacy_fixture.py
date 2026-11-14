from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from django.core.management import call_command
from django.test import TestCase
from django.contrib.auth import get_user_model


class LegacyFixtureTests(TestCase):
    def test_user_profile_roundtrip_preserves_primary_key_and_uuid(self):
        user = get_user_model().objects.create_user(email='fixture@example.test')
        user.profile.keycloak_id = uuid4()
        user.profile.save()
        original = (user.pk, user.profile.pk, user.profile.keycloak_id)
        output = StringIO()
        call_command('dumpdata', 'accounts', natural_foreign=True, stdout=output)
        user.delete()
        with TemporaryDirectory() as directory:
            fixture = Path(directory) / 'accounts.json'
            fixture.write_text(output.getvalue(), encoding='utf-8')
            call_command('loaddata', str(fixture), stdout=StringIO())
        restored = get_user_model().objects.get(email='fixture@example.test')
        self.assertEqual((restored.pk, restored.profile.pk, restored.profile.keycloak_id), original)
        self.assertFalse(restored.has_usable_password())
