from unittest.mock import patch

from django.apps import apps
from django.test import SimpleTestCase


class SchedulerStartupTests(SimpleTestCase):
    def test_app_loading_does_not_start_scheduler_in_gunicorn(self):
        with patch('sys.argv', ['gunicorn', 'config.wsgi:application']), patch(
            'apscheduler.schedulers.background.BackgroundScheduler'
        ) as scheduler:
            apps.get_app_config('notifications').ready()
        scheduler.assert_not_called()
