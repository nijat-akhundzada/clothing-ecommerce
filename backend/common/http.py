import json
import logging
from datetime import UTC, datetime
from time import monotonic
from uuid import uuid4

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .errors import AppError

logger = logging.getLogger("clothing")


class JsonFormatter(logging.Formatter):
    def format(self, record):
        event = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": getattr(record, "event", "framework"),
        }
        for key in (
            "request_id",
            "method",
            "path",
            "status",
            "duration_ms",
            "response_fields",
            "unknown_field_count",
            "order_id",
            "checkout_origin",
            "origin_validation",
            "operation",
            "reason",
        ):
            if hasattr(record, key):
                event[key] = getattr(record, key)
        return json.dumps(event)


class RequestLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = monotonic()
        request.request_id = uuid4().hex
        response = self.get_response(request)
        response["X-Request-ID"] = request.request_id
        logger.info(
            "request",
            extra={
                "event": "request",
                "request_id": request.request_id,
                "method": request.method,
                "path": request.path,
                "status": response.status_code,
                "duration_ms": round((monotonic() - start) * 1000, 2),
            },
        )
        return response


def api_exception_handler(exc, context):
    from rest_framework.response import Response
    from rest_framework.views import exception_handler

    if isinstance(exc, AppError):
        return Response({"code": exc.code, "detail": exc.detail}, status=exc.status)
    response = exception_handler(exc, context)
    if response is None:
        request = context["request"]
        logger.error(
            "api_failure",
            extra={
                "event": "api_failure",
                "request_id": getattr(request, "request_id", None),
            },
        )
        return Response(
            {"code": "internal_error", "detail": "An unexpected error occurred."},
            status=500,
        )
    data = response.data
    if response.status_code == 400:
        errors = data if isinstance(data, dict) else {"non_field_errors": data}
        fields = {
            key: [str(item) for item in value]
            if isinstance(value, list)
            else [str(value)]
            for key, value in errors.items()
        }
        response.data = {
            "code": "validation_error",
            "detail": "Check the submitted values.",
            "fields": fields,
        }
    else:
        code = {
            401: "not_authenticated",
            403: "permission_denied",
            404: "not_found",
            405: "method_not_allowed",
            415: "unsupported_media_type",
            429: "throttled",
        }.get(response.status_code, "request_error")
        detail = data.get("detail", "Request failed.")
        if response.status_code == 401:
            raw_code = str(data.get("code", getattr(detail, "code", "")))
            code = {
                "token_not_valid": "invalid_token",
                "user_not_found": "invalid_token",
                "no_active_account": "invalid_credentials",
            }.get(raw_code, code)
            if raw_code == "user_inactive":
                code = "invalid_token"
        response.data = {"code": code, "detail": str(detail)}
    return response


@require_GET
def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
