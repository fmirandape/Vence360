"""Middleware: correlación, cabeceras de seguridad, logs de acceso y métricas."""

import logging
import re
import time
import uuid

from prometheus_client import Counter, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging import correlation_id_var, tenant_id_var, user_id_var

logger = logging.getLogger("vence360.access")

HTTP_REQUESTS = Counter("vence360_http_requests_total", "Peticiones HTTP", ["method", "route", "status"])
HTTP_LATENCY = Histogram(
    "vence360_http_request_duration_seconds",
    "Latencia HTTP",
    ["method", "route"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
)

_VALID_CID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cache-Control": "no-store",
}


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        incoming = request.headers.get("X-Correlation-ID", "")
        cid = incoming if _VALID_CID.match(incoming) else uuid.uuid4().hex
        token = correlation_id_var.set(cid)
        tenant_id_var.set(None)
        user_id_var.set(None)
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
        finally:
            elapsed = time.perf_counter() - start
            route = request.scope.get("route")
            route_path = getattr(route, "path", "unmatched")
            HTTP_REQUESTS.labels(request.method, route_path, str(status)).inc()
            HTTP_LATENCY.labels(request.method, route_path).observe(elapsed)
            logger.info(
                "request",
                extra={
                    "extra_fields": {
                        "method": request.method,
                        "path": route_path,
                        "status": status,
                        "duration_ms": round(elapsed * 1000, 2),
                    }
                },
            )
            correlation_id_var.reset(token)
        response.headers["X-Correlation-ID"] = cid
        for k, v in SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        return response
