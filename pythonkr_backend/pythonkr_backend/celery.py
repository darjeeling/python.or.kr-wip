import os

import logfire
from celery import Celery
from celery.signals import worker_init, beat_init
from django.conf import settings


# Set the default Django settings module for the 'celery' program.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "pythonkr_backend.settings")

app = Celery("pythonkr_backend")


# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
# - namespace='CELERY' means all celery-related configuration keys
#   should have a `CELERY_` prefix.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Load task modules from all registered Django apps.
app.autodiscover_tasks()


def _instrument_celery(service_name):
    token = os.environ.get("LOGFIRE_TOKEN", "").strip()
    enabled = getattr(settings, "LOGFIRE_ENABLED", bool(token))
    if not enabled or not token:
        return

    if not getattr(settings, "LOGFIRE_CONFIGURED", False):
        service_version = os.environ.get("SHA", "").strip() or None
        configure_options = {
            "token": token,
            "send_to_logfire": True,
            "environment": os.environ.get("LOGFIRE_ENVIRONMENT", "prod"),
            "service_name": os.environ.get("LOGFIRE_SERVICE_NAME", service_name),
            "service_version": service_version,
        }
        if service_version:
            configure_options["code_source"] = logfire.CodeSource(
                repository="https://github.com/pythonkr/python.or.kr-backend",
                revision=service_version,
            )
        logfire.configure(**configure_options)

    logfire.instrument_celery()
    logfire.instrument_pydantic_ai()


@worker_init.connect()
def init_worker(*args, **kwargs):
    _instrument_celery("celery-worker")


@beat_init.connect()
def init_beat(*args, **kwargs):
    _instrument_celery("celery-beat")
