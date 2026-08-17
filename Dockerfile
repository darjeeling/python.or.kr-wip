# syntax=docker/dockerfile:1.7@sha256:a57df69d0ea827fb7266491f2813635de6f17269be881f696fbfdf2d83dda33e

ARG VCS_REF=unknown

FROM ghcr.io/astral-sh/uv:0.12.3@sha256:2d890623d310b57771ce840f0da5eed5fc6d657da05ffaa45d82797b53fa3abc AS uv

FROM python:3.12.13-slim-bookworm@sha256:4766d8b510c428e595d74b9cc5bbb2fae8e26316fffb4adc89908d79aacd58a2 AS python-dependencies

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /build
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

FROM node:22.22.3-bookworm-slim@sha256:e21fc383b50d5347dc7a9f1cae45b8f4e2f0d39f7ade28e4eef7d2934522b752 AS frontend

WORKDIR /build/pythonkr_backend
COPY pythonkr_backend/ ./
WORKDIR /build/pythonkr_backend/theme/static_src
RUN --mount=type=cache,target=/root/.npm \
    npm ci --ignore-scripts \
    && npm run build

FROM python:3.12.13-slim-bookworm@sha256:4766d8b510c428e595d74b9cc5bbb2fae8e26316fffb4adc89908d79aacd58a2 AS static-collector

ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY --from=python-dependencies /opt/venv /opt/venv
WORKDIR /app
COPY pythonkr_backend/ /app/pythonkr_backend/
COPY --from=frontend /build/pythonkr_backend/theme/static/ /app/pythonkr_backend/theme/static/
RUN DJANGO_SETTINGS_MODULE=pythonkr_backend.settings.build \
    python pythonkr_backend/manage.py collectstatic --clear --noinput

FROM python:3.12.13-slim-bookworm@sha256:4766d8b510c428e595d74b9cc5bbb2fae8e26316fffb4adc89908d79aacd58a2 AS runtime

ARG VCS_REF

LABEL org.opencontainers.image.source="https://github.com/pythonkr/python.or.kr-backend" \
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
