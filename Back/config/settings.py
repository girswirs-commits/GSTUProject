"""
Главный файл настроек проекта Django.
Здесь подключены все приложения (каталог, бронирование, кейклок),
настроена база данных PostgreSQL и параметры авторизации через Keycloak SSO.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Определяем базовую папку проекта (это папка Back)
BASE_DIR = Path(__file__).resolve().parent.parent

# Подгружаем переменные из .env файла (сначала смотрим в корне, если нет - в Back)
env_file = BASE_DIR.parent / '.env'
if env_file.exists():
    load_dotenv(env_file)
else:
    load_dotenv(BASE_DIR / '.env')

# Секретный ключ для подписи сессий и кук (в проде обязательно менять)
SECRET_KEY = os.environ['SECRET_KEY']

# Режим отладки: True для разработки, чтобы видеть ошибки, False для продакшна
DEBUG = os.environ.get('DEBUG', 'false').lower() in ('true', '1', 'yes')

# Разрешенные хосты (откуда можно слать запросы к сайту)
allowed_hosts_env = os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1')
if allowed_hosts_env == '*':
    ALLOWED_HOSTS = ['*']
else:
    ALLOWED_HOSTS = [h.strip() for h in allowed_hosts_env.split(',') if h.strip()]

# Список установленных приложений
INSTALLED_APPS = [
    # Стандартные приложения джанго (админка, сессии, статика)
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.postgres',  # нужно для работы с расширением btree_gist

    # Сторонние библиотеки
    'django_apscheduler',       # планировщик задач по расписанию
    'mozilla_django_oidc',      # вход через OpenID Connect (Keycloak)

    # Наши приложения проекта
    'equipment_media.apps.EquipmentMediaConfig',
    'api.apps.ApiConfig',                    # JSON REST API для взаимодействия с фронтендом
    'accounts.apps.AccountsConfig',          # профили пользователей и роли
    'equipment.apps.EquipmentConfig',        # оборудование, категории, заявки
    'bookings.apps.BookingsConfig',          # учет бронирования и защита от накладок
    'notifications.apps.NotificationsConfig',# автоотмена неявок и автоблокировка
    'keycloak_sync.apps.KeycloakSyncConfig',  # интеграция с Keycloak REST API
    'csv_import.apps.CsvImportConfig',       # загрузка пользователей пачками из CSV
]

# Промежуточные слои (middleware): обработка безопасности, сессий и CSRF
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'accounts.middleware.OIDCSessionRefresh',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'accounts.middleware.DisableClientSideCacheMiddleware',  # защита от показа устаревших данных из кеша после выхода
]

# Главный файл с маршрутами сайта
ROOT_URLCONF = 'config.urls'

# Настройка путей к HTML-шаблонам
FRONT_DIR = BASE_DIR.parent / 'Front'
template_dirs = []
if (FRONT_DIR / 'templates').exists():
    template_dirs.append(FRONT_DIR / 'templates')
template_dirs.append(BASE_DIR / 'templates')

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': template_dirs,
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                # Стандартные контексты джанго
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # Наш контекст: прокидывает флаги админа и блокировки во все шаблоны
                'accounts.context_processors.auth_roles',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# Говорим Django использовать нашу кастомную модель пользователя с уникальным email
AUTH_USER_MODEL = 'accounts.User'

# Подключение к базе данных PostgreSQL 16
db_host = os.environ.get('POSTGRES_HOST', 'localhost')
db_name = os.environ.get('POSTGRES_DB', 'gstu_db')
db_user = os.environ.get('POSTGRES_USER', 'gstu_user')
db_password = os.environ.get('POSTGRES_PASSWORD', '')
db_port = os.environ.get('POSTGRES_PORT', '5432')

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': db_name,
        'USER': db_user,
        'PASSWORD': db_password,
        'HOST': db_host,
        'PORT': db_port,
        'OPTIONS': {
            'options': '-c search_path=app,public',
        },
    }
}

# Бэкенды входа: сначала пробуем через Keycloak OIDC, если нет - обычный джанговский
AUTHENTICATION_BACKENDS = (
    'accounts.backends.KeycloakOIDCAuthenticationBackend',
)

# Настройки Keycloak и OpenID Connect
# Внешний урл видит браузер (localhost), внутренний - контейнер Django (keycloak:8080)
KEYCLOAK_SERVER_URL = os.environ.get('KEYCLOAK_SERVER_URL', 'http://localhost:8080/').rstrip('/')
KEYCLOAK_INTERNAL_URL = os.environ.get('KEYCLOAK_INTERNAL_URL', KEYCLOAK_SERVER_URL).rstrip('/')
KEYCLOAK_REALM = os.environ.get('KEYCLOAK_REALM', 'gstu')
KEYCLOAK_URL = f"{KEYCLOAK_SERVER_URL}/realms/{KEYCLOAK_REALM}"

OIDC_RP_CLIENT_ID = os.environ.get('OIDC_RP_CLIENT_ID', 'gstu-app')
OIDC_RP_CLIENT_SECRET = os.environ.get('OIDC_RP_CLIENT_SECRET', '')
OIDC_RP_SIGN_ALGO = 'RS256'  # криптографический алгоритм подписи токенов

# Адреса эндпоинтов авторизации, выдачи токенов и выхода
OIDC_OP_AUTHORIZATION_ENDPOINT = f"{KEYCLOAK_SERVER_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/auth"
OIDC_OP_TOKEN_ENDPOINT = f"{KEYCLOAK_INTERNAL_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/token"
OIDC_OP_USER_ENDPOINT = f"{KEYCLOAK_INTERNAL_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/userinfo"
OIDC_OP_JWKS_ENDPOINT = f"{KEYCLOAK_INTERNAL_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/certs"
OIDC_OP_LOGOUT_ENDPOINT = f"{KEYCLOAK_SERVER_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/logout"

# Сохраняем токены в сессии пользователя
OIDC_STORE_ACCESS_TOKEN = False
OIDC_STORE_ID_TOKEN = True
OIDC_VERIFY_SSL = os.environ.get('OIDC_VERIFY_SSL', 'true').lower() in ('true', '1', 'yes')
OIDC_TIMEOUT = 10
OIDC_OP_ISSUER = KEYCLOAK_URL
OIDC_USE_NONCE = True
OIDC_USE_PKCE = True
OIDC_PKCE_CODE_CHALLENGE_METHOD = 'S256'

# Автосоздание пользователя при первом успешном входе через Keycloak
OIDC_CREATE_USER = True

OIDC_RP_SCOPES = 'openid email profile'
OIDC_CALLBACK_CLASS = 'accounts.views.CustomOIDCCallbackView'
OIDC_AUTHENTICATE_CLASS = 'accounts.views.CustomOIDCAuthenticateView'

# Отдельный service account realm gstu, без master-логина и пароля.
KEYCLOAK_SERVICE_CLIENT_ID = os.environ.get('KEYCLOAK_SERVICE_CLIENT_ID', 'gstu-provisioner')
KEYCLOAK_SERVICE_CLIENT_SECRET = os.environ.get('KEYCLOAK_SERVICE_CLIENT_SECRET', '')
APP_ADMIN_EMAIL = os.environ.get('APP_ADMIN_EMAIL', '')

# Куда перекидывать пользователя при входе и выходе
LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

# Проверки сложности паролей
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 6}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Язык и часовой пояс
LANGUAGE_CODE = 'ru-ru'
TIME_ZONE = 'Europe/Minsk'
USE_I18N = True
USE_TZ = True

# Статические файлы (наши CSS, JS скрипты)
STATIC_URL = '/static/'
static_dirs = []
if (FRONT_DIR / 'static').exists():
    static_dirs.append(FRONT_DIR / 'static')
STATICFILES_DIRS = static_dirs
STATIC_ROOT = BASE_DIR / 'staticfiles'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Настройки для планировщика задач APScheduler
APSCHEDULER_DATETIME_FORMAT = "N j, Y, f:s a"
APSCHEDULER_RUN_NOW_TIMEOUT = 25

# Периодическое подтверждение полномочий через OIDC, включая Django admin.
OIDC_RENEW_ID_TOKEN_EXPIRY_SECONDS = 300
OIDC_EXEMPT_URLS = ['/health/', '/accounts/login/', '/accounts/logout/', '/admin/logout/', '/admin/login/']
SESSION_COOKIE_AGE = 36000
APP_ORIGIN = os.environ.get('APP_ORIGIN', 'http://localhost:8000').rstrip('/')

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '[{asctime}] {levelname} {name}: {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
    },
}

# Внутренний адрес используется для S3 I/O, внешний - только для подписания ссылок.
S3_ENDPOINT_URL = os.environ.get('S3_ENDPOINT_URL', 'http://minio:9000')
S3_PUBLIC_ENDPOINT_URL = os.environ.get('S3_PUBLIC_ENDPOINT_URL', APP_ORIGIN)
S3_BUCKET = os.environ.get('S3_BUCKET', 'gstu-media')
S3_ACCESS_KEY = os.environ.get('S3_ACCESS_KEY', '')
S3_SECRET_KEY = os.environ.get('S3_SECRET_KEY', '')
S3_REGION = os.environ.get('S3_REGION', 'us-east-1')
S3_URL_TTL = 3600
MEDIA_IMAGE_MAX_BYTES = 5 * 1024 * 1024
MEDIA_PDF_MAX_BYTES = 20 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = MEDIA_PDF_MAX_BYTES + 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
CSRF_TRUSTED_ORIGINS = [APP_ORIGIN]
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = APP_ORIGIN.startswith('https://')
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
TEST_RUNNER = 'equipment_media.test_runner.LiquibaseSchemaRunner'

CSRF_FAILURE_VIEW = 'api.decorators.csrf_failure'
