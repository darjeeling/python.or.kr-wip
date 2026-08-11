# syntax=docker/dockerfile:1.7@sha256:a57df69d0ea827fb7266491f2813635de6f17269be881f696fbfdf2d83dda33e

ARG VCS_REF=unknown

FROM ghcr.io/astral-sh/uv:0.7.12@sha256:4faec156e35a5f345d57804d8858c6ba1cf6352ce5f4bffc11b7fdebdef46a38 AS uv

FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS python-dependencies

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /build
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

FROM node:22.16.0-bookworm-slim@sha256:048ed02c5fd52e86fda6fbd2f6a76cf0d4492fd6c6fee9e2c463ed5108da0e34 AS frontend

WORKDIR /build/pythonkr_backend
COPY pythonkr_backend/ ./
WORKDIR /build/pythonkr_backend/theme/static_src
RUN --mount=type=cache,target=/root/.npm \
    npm ci --ignore-scripts \
    && npm run build

FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS static-collector

ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY --from=python-dependencies /opt/venv /opt/venv
WORKDIR /app
COPY pythonkr_backend/ /app/pythonkr_backend/
COPY --from=frontend /build/pythonkr_backend/theme/static/ /app/pythonkr_backend/theme/static/
RUN DJANGO_SETTINGS_MODULE=pythonkr_backend.settings.build \
    python pythonkr_backend/manage.py collectstatic --clear --noinput

FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS runtime

ARG VCS_REF

LABEL org.opencontainers.image.source="https://github.com/pythonkr/python.or.kr-wip" \
    org.opencontainers.image.revision="${VCS_REF}" \
    org.opencontainers.image.title="python.or.kr" \
    org.opencontainers.image.licenses="MIT"

ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=pythonkr_backend.settings.k8s \
    HOME=/tmp \
    XDG_CACHE_HOME=/tmp/.cache

RUN groupadd --gid 10001 pythonkr \
    && useradd --uid 10001 --gid pythonkr --no-create-home --home-dir /tmp \
        --shell /usr/sbin/nologin pythonkr \
    && mkdir -p /var/lib/pythonkr/media \
    && chown -R pythonkr:pythonkr /var/lib/pythonkr

COPY --from=python-dependencies /opt/venv /opt/venv
COPY --from=static-collector --chown=10001:10001 /app/pythonkr_backend /app/pythonkr_backend
COPY --from=static-collector --chown=10001:10001 /app/staticfiles /app/staticfiles

WORKDIR /app/pythonkr_backend
USER 10001:10001
EXPOSE 8080
STOPSIGNAL SIGTERM

CMD ["gunicorn", "--workers=2", "--bind=0.0.0.0:8080", "--access-logfile=-", "--error-logfile=-", "--worker-tmp-dir=/tmp", "pythonkr_backend.wsgi:application"]
