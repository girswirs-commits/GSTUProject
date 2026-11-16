"""Изолированные media/SQL проверки до подключения общего API URLConf."""
from config.settings import *  # noqa: F403
ROOT_URLCONF = 'infra_tests.urls'
CSRF_FAILURE_VIEW = 'django.views.csrf.csrf_failure'
