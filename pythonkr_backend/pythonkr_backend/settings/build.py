"""Secret-free settings used only while collecting static files in the image."""

from .base import *  # noqa: F403

DEBUG = False
SECRET_KEY = "build-only-key-7x3m9q5v2n8c4r6w1z0k"
ALLOWED_HOSTS = ["localhost"]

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

STATIC_URL = "/static/"
STATIC_ROOT = "/app/staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = "/tmp/pythonkr-build-media"
BUILD_DIR = "/tmp/pythonkr-bakery-build"
EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True
LOGFIRE_ENABLED = False
