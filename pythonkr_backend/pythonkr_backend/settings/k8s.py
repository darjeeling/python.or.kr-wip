"""Production settings for the Kubernetes deployment.

All deployment-specific values come from the environment.  This module is
intentionally independent from the legacy ``prod`` settings so the cx43
staging deployment can be validated without changing the current service.
"""

import os
from urllib.parse import quote, urlsplit

from celery.schedules import crontab
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ImproperlyConfigured(f"{name} must be a boolean value")


def _env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} must be an integer") from exc


def _env_list(name: str, default: str = "") -> list[str]:
    return [
        item.strip()
        for item in os.environ.get(name, default).split(",")
        if item.strip()
    ]


def _required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"{name} must be set")
    return value


DEBUG = False
SECRET_KEY = _required_env("DJANGO_SECRET_KEY")

PUBLIC_URL = _required_env("DJANGO_PUBLIC_URL").rstrip("/")
public_url = urlsplit(PUBLIC_URL)
if public_url.scheme != "https" or not public_url.hostname:
    raise ImproperlyConfigured("DJANGO_PUBLIC_URL must be an absolute https URL")

ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", public_url.hostname)
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must contain at least one host")

CSRF_TRUSTED_ORIGINS = _env_list("DJANGO_CSRF_TRUSTED_ORIGINS", PUBLIC_URL)
if any(not origin.startswith("https://") for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured("DJANGO_CSRF_TRUSTED_ORIGINS must contain https origins")

INSTALLED_APPS = [  # noqa: F405
    app
    for app in INSTALLED_APPS  # noqa: F405
    if app != "django_browser_reload"
]
MIDDLEWARE = [  # noqa: F405
    middleware
    for middleware in MIDDLEWARE  # noqa: F405
    if middleware != "django_browser_reload.middleware.BrowserReloadMiddleware"
]

database_options = {"connect_timeout": _env_int("POSTGRES_CONNECT_TIMEOUT", 5)}
postgres_sslmode = os.environ.get("POSTGRES_SSLMODE", "").strip()
if postgres_sslmode:
    database_options["sslmode"] = postgres_sslmode

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _required_env("POSTGRES_DB"),
        "USER": _required_env("POSTGRES_USER"),
        "PASSWORD": _required_env("POSTGRES_PASSWORD"),
        "HOST": _required_env("POSTGRES_HOST"),
        "PORT": _env_int("POSTGRES_PORT", 5432),
        "CONN_MAX_AGE": _env_int("POSTGRES_CONN_MAX_AGE", 60),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": database_options,
    }
}

TIME_ZONE = os.environ.get("DJANGO_TIME_ZONE", "Asia/Seoul")

STATIC_URL = os.environ.get("DJANGO_STATIC_URL", "/static/")
STATIC_ROOT = os.environ.get("DJANGO_STATIC_ROOT", "/app/staticfiles")
MEDIA_URL = os.environ.get("DJANGO_MEDIA_URL", "/media/")
MEDIA_ROOT = os.environ.get("DJANGO_MEDIA_ROOT", "/var/lib/pythonkr/media")
BUILD_DIR = os.environ.get("DJANGO_BAKERY_BUILD_DIR", "/tmp/pythonkr-bakery")
PKDOC_HTTP_TIMEOUT_SECONDS = _env_int("PKDOC_HTTP_TIMEOUT_SECONDS", 10)

WAGTAILADMIN_BASE_URL = f"{PUBLIC_URL}/cms/"

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
SECURE_SSL_REDIRECT = _env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
# Probes must exercise the view itself instead of treating an HTTPS redirect as healthy.
SECURE_REDIRECT_EXEMPT = [r"^healthz/?$", r"^readyz/?$"]
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_HSTS_SECONDS = _env_int("DJANGO_SECURE_HSTS_SECONDS", 31_536_000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool(
    "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", True
)
SECURE_HSTS_PRELOAD = _env_bool("DJANGO_SECURE_HSTS_PRELOAD", True)
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

EMAIL_BACKEND = os.environ.get(
    "DJANGO_EMAIL_BACKEND", "django.core.mail.backends.dummy.EmailBackend"
)
EMAIL_HOST = os.environ.get("DJANGO_EMAIL_HOST", "localhost")
EMAIL_PORT = _env_int("DJANGO_EMAIL_PORT", 25)
EMAIL_HOST_USER = os.environ.get("DJANGO_EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("DJANGO_EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = _env_bool("DJANGO_EMAIL_USE_TLS", False)
EMAIL_USE_SSL = _env_bool("DJANGO_EMAIL_USE_SSL", False)
DEFAULT_FROM_EMAIL = os.environ.get("DJANGO_DEFAULT_FROM_EMAIL", "webmaster@localhost")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "console": {
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "console",
        }
    },
    "root": {
        "handlers": ["console"],
        "level": os.environ.get("DJANGO_LOG_LEVEL", "INFO"),
    },
    "loggers": {
        "django.db.backends": {
            "handlers": ["console"],
            "level": os.environ.get("DJANGO_DB_LOG_LEVEL", "WARNING"),
            "propagate": False,
        }
    },
}

broker_url = os.environ.get("CELERY_BROKER_URL", "").strip()
if not broker_url:
    broker_username = quote(_required_env("CELERY_BROKER_USERNAME"), safe="")
    broker_password = quote(_required_env("CELERY_BROKER_PASSWORD"), safe="")
    broker_host = _required_env("CELERY_BROKER_HOST")
    broker_port = _env_int("CELERY_BROKER_PORT", 5672)
    broker_vhost = quote(_required_env("CELERY_BROKER_VHOST"), safe="")
    broker_url = f"amqp://{broker_username}:{broker_password}@{broker_host}:{broker_port}/{broker_vhost}"

CELERY_BROKER_URL = broker_url
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BROKER_CONNECTION_TIMEOUT = _env_int("CELERY_BROKER_CONNECTION_TIMEOUT", 10)
CELERY_BROKER_HEARTBEAT = _env_int("CELERY_BROKER_HEARTBEAT", 30)
CELERY_TASK_ALWAYS_EAGER = False
CELERY_TASK_EAGER_PROPAGATES = False
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = _env_int("CELERY_TASK_TIME_LIMIT", 30 * 60)
CELERY_RESULT_BACKEND = "django-db"
CELERY_TIMEZONE = TIME_ZONE
CELERY_ENABLE_UTC = True
CELERY_BEAT_SCHEDULE_FILENAME = "/tmp/celerybeat-schedule"

# Staging must opt in to periodic work.  The non-database scheduler also prevents
# restored django-celery-beat rows from firing if someone starts beat by mistake.
CELERY_ENABLE_PERIODIC_TASKS = _env_bool("CELERY_ENABLE_PERIODIC_TASKS", False)
if CELERY_ENABLE_PERIODIC_TASKS:
    CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
    CELERY_BEAT_SCHEDULE = {
        "crawl-rss-feeds": {
            "task": "curation.tasks.crawl_rss",
            "schedule": crontab(minute="*/10"),
            "options": {"queue": "celery"},
        },
        "crawl-rss-item-content": {
            "task": "curation.tasks.crawl_rss_item_content",
            "schedule": crontab(minute="*/10"),
            "options": {"queue": "celery"},
        },
        "translate-pending-rss-item": {
            "task": "curation.tasks.translate_pending_rss_item",
            "schedule": crontab(minute="*/10"),
            "options": {"queue": "celery"},
        },
    }
else:
    CELERY_BEAT_SCHEDULER = "celery.beat:PersistentScheduler"
    CELERY_BEAT_SCHEDULE = {}

LOGFIRE_ENABLED = _env_bool("LOGFIRE_ENABLED", False)
LOGFIRE_CONFIGURED = False
if LOGFIRE_ENABLED:
    import logfire

    logfire_token = _required_env("LOGFIRE_TOKEN")
    service_version = os.environ.get("SHA", "").strip() or None
    configure_options = {
        "token": logfire_token,
        "send_to_logfire": True,
        "environment": os.environ.get("LOGFIRE_ENVIRONMENT", "staging"),
        "service_name": os.environ.get("LOGFIRE_SERVICE_NAME", "pythonkr-web"),
        "service_version": service_version,
    }
    if service_version:
        configure_options["code_source"] = logfire.CodeSource(
            repository="https://github.com/pythonkr/python.or.kr-backend",
            revision=service_version,
        )
    logfire.configure(**configure_options)
    logfire.instrument_django()
    logfire.instrument_system_metrics()
    LOGFIRE_CONFIGURED = True
