"""
Django settings for resolve_backend project.

All runtime configuration comes from environment variables (a local .env file is
also honoured by python-decouple for development; never commit .env).
"""
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from decouple import Csv, config as env_config
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Security / environment
# ---------------------------------------------------------------------------
SECRET_KEY = env_config("DJANGO_SECRET_KEY", default="dev-insecure-change-me")

DEBUG = env_config("DJANGO_DEBUG", default="True", cast=bool)

ALLOWED_HOSTS = env_config(
    "DJANGO_ALLOWED_HOSTS",
    default="localhost,127.0.0.1",
    cast=Csv(),
)

# Trusted origins for CSRF (django 4.0+)
CSRF_TRUSTED_ORIGINS = env_config(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    default="http://localhost:5173,http://127.0.0.1:5173",
    cast=Csv(),
)

# API schema / Swagger / ReDoc are disabled by default in production. When
# enabled they still require an authenticated Django staff user (see urls.py).
ENABLE_API_DOCS = env_config(
    "ENABLE_API_DOCS", default="True" if DEBUG else "False", cast=bool
)

# Application definition
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third party
    "rest_framework",
    "rest_framework.authtoken",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    # Local apps
    "accounts",
    "organizations",
    "teams",
    "customers",
    "tickets",
    "conversations",
    "notifications",
    "audit",
    "tasks",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
def _database_config() -> dict:
    """Build the PostgreSQL connection from DATABASE_URL or POSTGRES_* vars.

    Supabase notes:
    - Use the Supavisor connection pooler host (IPv4-compatible).
    - sslmode defaults to "prefer"; set POSTGRES_SSLMODE=require (or include
      ?sslmode=require in DATABASE_URL) for Supabase.
    - Transaction pooling (port 6543) requires DISABLE_SERVER_SIDE_CURSORS=True
      and DB_CONN_MAX_AGE=0. Session pooling/direct connections may use a
      non-zero DB_CONN_MAX_AGE.
    """
    options: dict[str, str] = {}
    sslmode = env_config("POSTGRES_SSLMODE", default="prefer").strip()
    if sslmode:
        options["sslmode"] = sslmode

    database_url = env_config("DATABASE_URL", default="").strip()
    if database_url:
        parsed = urlparse(database_url)
        if parsed.scheme not in ("postgres", "postgresql"):
            raise ImproperlyConfigured(
                "DATABASE_URL must use the postgres:// or postgresql:// scheme."
            )
        config = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed.path.lstrip("/")),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "",
            "PORT": str(parsed.port or 5432),
        }
        for key, values in parse_qs(parsed.query).items():
            if key in (
                "sslmode",
                "sslrootcert",
                "connect_timeout",
                "options",
                "target_session_attrs",
            ):
                options[key] = values[-1]
    else:
        config = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env_config("POSTGRES_DB", default="resolve_db"),
            "USER": env_config("POSTGRES_USER", default="resolve_app"),
            "PASSWORD": env_config("POSTGRES_PASSWORD", default="resolve_app_dev"),
            "HOST": env_config("POSTGRES_HOST", default="127.0.0.1"),
            # Local development uses port 5433 (see .env.example); Supabase
            # pooler uses 6543 (transaction) or 5432 (session/direct).
            "PORT": env_config("POSTGRES_PORT", default="5433"),
        }

    config["OPTIONS"] = options
    # Set DB_CONN_MAX_AGE=0 when using Supabase transaction pooling (port
    # 6543). A non-zero value is fine for local dev, long-running hosts using
    # session pooling, or direct connections.
    config["CONN_MAX_AGE"] = env_config("DB_CONN_MAX_AGE", default="60", cast=int)
    config["CONN_HEALTH_CHECKS"] = env_config(
        "DB_CONN_HEALTH_CHECKS", default="True", cast=bool
    )
    config["DISABLE_SERVER_SIDE_CURSORS"] = env_config(
        "DISABLE_SERVER_SIDE_CURSORS", default="False", cast=bool
    )
    return config


DATABASES = {"default": _database_config()}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Custom user model
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"

# ---------------------------------------------------------------------------
# Password validation
# https://docs.djangoproject.com/en/6.1/ref/settings/#auth-password-validators
# ---------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# ---------------------------------------------------------------------------
# Internationalization
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static files (CSS, JavaScript)
# ---------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# ---------------------------------------------------------------------------
# Media files (private user uploads)
# ---------------------------------------------------------------------------
MEDIA_URL = "/media/"
MEDIA_ROOT = env_config("MEDIA_ROOT", default=str(BASE_DIR / "media"))
ATTACHMENT_MAX_SIZE_BYTES = env_config(
    "ATTACHMENT_MAX_SIZE_BYTES", default=str(10 * 1024 * 1024), cast=int
)

# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
# Static files: WhiteNoise compressed + manifest (hashed names). Django 6 uses
# STORAGES; the legacy STATICFILES_STORAGE setting is ignored.
#
# Default (uploads): filesystem storage for local development. In production
# set USE_S3_STORAGE=True and configure a private S3-compatible bucket
# (Supabase Storage S3 endpoint, AWS S3, R2, ...) so attachments are never
# stored on ephemeral local disk.
USE_S3_STORAGE = env_config("USE_S3_STORAGE", default="False", cast=bool)

if USE_S3_STORAGE:
    AWS_ACCESS_KEY_ID = env_config("AWS_ACCESS_KEY_ID", default="")
    AWS_SECRET_ACCESS_KEY = env_config("AWS_SECRET_ACCESS_KEY", default="")
    AWS_STORAGE_BUCKET_NAME = env_config("AWS_STORAGE_BUCKET_NAME", default="")
    AWS_S3_REGION_NAME = env_config("AWS_S3_REGION_NAME", default="")
    AWS_S3_ENDPOINT_URL = env_config("AWS_S3_ENDPOINT_URL", default="")
    AWS_S3_SIGNATURE_VERSION = env_config(
        "AWS_S3_SIGNATURE_VERSION", default="s3v4"
    )
    AWS_S3_ADDRESSING_STYLE = env_config("AWS_S3_ADDRESSING_STYLE", default="path")
    AWS_QUERYSTRING_EXPIRE = env_config("AWS_QUERYSTRING_EXPIRE", default="300", cast=int)
    AWS_S3_FILE_OVERWRITE = False
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = True

    _default_storage = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "access_key": AWS_ACCESS_KEY_ID,
            "secret_key": AWS_SECRET_ACCESS_KEY,
            "bucket_name": AWS_STORAGE_BUCKET_NAME,
            "region_name": AWS_S3_REGION_NAME or None,
            "endpoint_url": AWS_S3_ENDPOINT_URL or None,
            "signature_version": AWS_S3_SIGNATURE_VERSION,
            "addressing_style": AWS_S3_ADDRESSING_STYLE,
            "file_overwrite": False,
            "querystring_auth": True,
            "querystring_expire": AWS_QUERYSTRING_EXPIRE,
            "default_acl": None,
        },
    }
else:
    _default_storage = {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    }

STORAGES = {
    "default": _default_storage,
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------
_RENDERER_CLASSES = ["rest_framework.renderers.JSONRenderer"]
if DEBUG:
    _RENDERER_CLASSES.append("rest_framework.renderers.BrowsableAPIRenderer")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_RENDERER_CLASSES": _RENDERER_CLASSES,
    # Per-scope throttling for unauthenticated auth endpoints. Uses Django's
    # default cache; configure a shared cache (e.g. Redis) if you run multiple
    # worker processes and need a globally shared rate limit.
    "DEFAULT_THROTTLE_RATES": {
        "auth_login": env_config("THROTTLE_AUTH_LOGIN", default="10/min"),
        "auth_register": env_config("THROTTLE_AUTH_REGISTER", default="10/hour"),
        "auth_password_reset": env_config(
            "THROTTLE_AUTH_PASSWORD_RESET", default="10/hour"
        ),
    },
}

# ---------------------------------------------------------------------------
# drf-spectacular (API docs)
# ---------------------------------------------------------------------------
SPECTACULAR_SETTINGS = {
    "TITLE": "Resolve API",
    "DESCRIPTION": "Customer support management platform API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
}

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
CORS_ALLOW_ALL_ORIGINS = DEBUG
if not DEBUG:
    CORS_ALLOWED_ORIGINS = env_config(
        "CORS_ALLOWED_ORIGINS",
        default="",
        cast=Csv(),
    )
CORS_ALLOW_CREDENTIALS = True


# ---------------------------------------------------------------------------
# Password reset / email
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env_config(
    "DJANGO_EMAIL_BACKEND",
    default="django.core.mail.backends.console.EmailBackend",
)
EMAIL_HOST = env_config("EMAIL_HOST", default="")
EMAIL_PORT = env_config("EMAIL_PORT", default="587", cast=int)
EMAIL_HOST_USER = env_config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env_config("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env_config("EMAIL_USE_TLS", default="True", cast=bool)
EMAIL_USE_SSL = env_config("EMAIL_USE_SSL", default="False", cast=bool)
EMAIL_TIMEOUT = env_config("EMAIL_TIMEOUT", default="10", cast=int)
DEFAULT_FROM_EMAIL = env_config(
    "DJANGO_DEFAULT_FROM_EMAIL", default="Resolve <noreply@resolve.local>"
)
FRONTEND_BASE_URL = env_config("FRONTEND_BASE_URL", default="http://localhost:5173")

# Background task handlers (imported by tasks.apps.ready() so @register runs)
TASK_HANDLER_MODULES = env_config(
    "TASK_HANDLER_MODULES", default="accounts.tasks", cast=Csv()
)
# Worker lease. Must exceed the longest scheduled job runtime (the GitHub
# Actions job timeout is 10 minutes) so an active task is never reclaimed
# prematurely by stale-task recovery.
TASK_LEASE_SECONDS = env_config("TASK_LEASE_SECONDS", default="900", cast=int)
# Optional identifier recorded on claimed tasks for observability.
TASK_WORKER_ID = env_config("TASK_WORKER_ID", default="")

# ---------------------------------------------------------------------------
# File upload limits
# ---------------------------------------------------------------------------
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # 5 MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10 MB


# ---------------------------------------------------------------------------
# Security (production)
# ---------------------------------------------------------------------------
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_config(
        "DJANGO_SECURE_SSL_REDIRECT", default="True", cast=bool
    )
    # Health checks from the hosting platform's internal prober must not be
    # redirected to HTTPS.
    SECURE_REDIRECT_EXEMPT = [r"^health$"]
    SECURE_HSTS_SECONDS = env_config(
        "DJANGO_SECURE_HSTS_SECONDS", default="31536000", cast=int
    )
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_config(
        "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", default="True", cast=bool
    )
    SECURE_HSTS_PRELOAD = env_config(
        "DJANGO_SECURE_HSTS_PRELOAD", default="False", cast=bool
    )
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = env_config(
        "DJANGO_SECURE_REFERRER_POLICY", default="same-origin"
    )
    X_FRAME_OPTIONS = "DENY"


def _validate_production_settings() -> None:
    """Fail fast when production is missing required security config."""
    problems: list[str] = []

    if SECRET_KEY == "dev-insecure-change-me" or len(SECRET_KEY) < 50:
        problems.append(
            "DJANGO_SECRET_KEY must be a random value of at least 50 characters."
        )
    if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
        problems.append(
            "DJANGO_ALLOWED_HOSTS must list explicit hostnames (wildcard '*' is not allowed)."
        )
    if not CORS_ALLOWED_ORIGINS:
        problems.append(
            "CORS_ALLOWED_ORIGINS must be set to the frontend origin(s)."
        )
    if not CSRF_TRUSTED_ORIGINS:
        problems.append("DJANGO_CSRF_TRUSTED_ORIGINS must be set.")

    insecure_email_backends = (
        "console.EmailBackend",
        "locmem.EmailBackend",
        "filebased.EmailBackend",
        "dummy.EmailBackend",
    )
    if EMAIL_BACKEND.endswith(insecure_email_backends):
        problems.append(
            "DJANGO_EMAIL_BACKEND must be a real delivery backend in production "
            "(e.g. django.core.mail.backends.smtp.EmailBackend)."
        )
    elif "smtp" in EMAIL_BACKEND and not EMAIL_HOST:
        problems.append("EMAIL_HOST must be set when using the SMTP email backend.")
    if EMAIL_USE_TLS and EMAIL_USE_SSL:
        problems.append("EMAIL_USE_TLS and EMAIL_USE_SSL cannot both be True.")

    if USE_S3_STORAGE:
        missing = [
            name
            for name, value in (
                ("AWS_ACCESS_KEY_ID", AWS_ACCESS_KEY_ID),
                ("AWS_SECRET_ACCESS_KEY", AWS_SECRET_ACCESS_KEY),
                ("AWS_STORAGE_BUCKET_NAME", AWS_STORAGE_BUCKET_NAME),
            )
            if not value
        ]
        if missing:
            problems.append(
                "USE_S3_STORAGE requires: " + ", ".join(missing)
            )

    if problems:
        raise ImproperlyConfigured(
            "Unsafe or incomplete production configuration:\n- "
            + "\n- ".join(problems)
        )


if not DEBUG:
    _validate_production_settings()
