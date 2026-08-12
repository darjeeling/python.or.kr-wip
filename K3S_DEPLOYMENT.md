# K3s runtime contract

The image is intentionally immutable and does not migrate the database, load
fixtures, build assets, or create users when a pod starts.

## Container contract

- User/group: `10001:10001`
- Working directory: `/app/pythonkr_backend`
- HTTP port: `8080`
- Writable scratch space: `/tmp`
- Collected static assets (immutable): `/app/staticfiles`, served at `/static/`
- Persistent media: `/var/lib/pythonkr/media`, served at `/media/`

Static and media files must be served by a reverse proxy or sidecar.  A static
sidecar can receive the immutable assets through an init container that copies
`/app/staticfiles/.` into a shared `emptyDir`.  Media must be backed by a
persistent volume mounted at `/var/lib/pythonkr/media`; it must not be copied
into the image.

Use an `emptyDir` at `/tmp` when the pod uses `readOnlyRootFilesystem: true`.

## Commands

Run each role as a separate Kubernetes workload:

```text
# Web (the image default)
gunicorn --workers=2 --bind=0.0.0.0:8080 --access-logfile=- --error-logfile=- --worker-tmp-dir=/tmp pythonkr_backend.wsgi:application

# Worker
celery -A pythonkr_backend worker --loglevel=INFO

# Beat (do not run in staging until periodic work is explicitly approved)
celery -A pythonkr_backend beat --loglevel=INFO

# One-shot migration Job
python manage.py migrate --noinput
```

`CELERY_ENABLE_PERIODIC_TASKS` defaults to false.  With that default, Celery
uses an empty non-database schedule, so periodic rows restored from production
cannot run accidentally.  Keep the beat workload suspended/scaled to zero as
an additional deployment guard.

## Health probes

- `GET /healthz`: liveness; never queries the database.
- `GET /readyz`: readiness; returns 503 when `SELECT 1` fails.

Both paths bypass HTTPS redirection so a pod-local HTTP probe reaches the view.
Because host validation remains strict, set the probe's `Host` header to a host
listed in `DJANGO_ALLOWED_HOSTS`.

## Required environment

```text
DJANGO_SETTINGS_MODULE=pythonkr_backend.settings.k8s
DJANGO_SECRET_KEY
DJANGO_PUBLIC_URL
POSTGRES_DB
POSTGRES_USER
POSTGRES_PASSWORD
POSTGRES_HOST
CELERY_BROKER_URL
```

Instead of `CELERY_BROKER_URL`, set all of
`CELERY_BROKER_USERNAME`, `CELERY_BROKER_PASSWORD`,
`CELERY_BROKER_HOST`, and `CELERY_BROKER_VHOST`.

Useful optional values are:

```text
DJANGO_ALLOWED_HOSTS                 # defaults to DJANGO_PUBLIC_URL host
DJANGO_CSRF_TRUSTED_ORIGINS          # defaults to DJANGO_PUBLIC_URL
POSTGRES_PORT                        # 5432
POSTGRES_SSLMODE
CELERY_BROKER_PORT                   # 5672
DJANGO_EMAIL_BACKEND                 # dummy backend by default
CELERY_ENABLE_PERIODIC_TASKS         # false by default
LOGFIRE_ENABLED                      # false by default
LOGFIRE_TOKEN                        # required only when LOGFIRE_ENABLED=true
LOGFIRE_SERVICE_NAME
LOGFIRE_ENVIRONMENT
PKDOC_HTTP_TIMEOUT_SECONDS           # 10 seconds by default
SHA
```

Comma-separate multiple allowed hosts or CSRF origins.  The staging hostname is
deployment data and is not embedded in the image or settings.

## Legacy production merge gate

The former production Django key was committed in `settings/base.py` and must
be treated as compromised; this branch deliberately removes it.  Do not merge
the branch into `main` while the legacy `pk.iz4u.net` auto-deploy workflow is
still active unless that host first receives a new root-only
`DJANGO_SECRET_KEY` or the workflow is disabled for the K3s cutover.  Rotating
the key intentionally invalidates existing browser sessions.
