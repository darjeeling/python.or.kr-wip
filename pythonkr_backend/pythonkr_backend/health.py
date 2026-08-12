"""Kubernetes liveness and readiness endpoints."""

import logging

from django.db import connection
from django.db.utils import DatabaseError
from django.http import JsonResponse
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


def _response(status: str, *, http_status: int = 200) -> JsonResponse:
    response = JsonResponse({"status": status}, status=http_status)
    response["Cache-Control"] = "no-store"
    return response


@require_GET
def healthz(_request):
    """Report that the Django process can serve requests; never touch the DB."""

    return _response("ok")


@require_GET
def readyz(_request):
    """Report readiness only after the primary database answers a query."""

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError as exc:
        logger.warning("Database readiness check failed: %s", exc)
        return _response("unavailable", http_status=503)
    return _response("ok")
