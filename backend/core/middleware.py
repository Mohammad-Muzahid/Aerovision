"""HTTP middleware: request IDs, access logging, request metrics and secure response headers."""

import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from prometheus_client import Counter, Histogram

logger = logging.getLogger("aerovision.http")

REQUESTS = Counter("aerovision_http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("aerovision_http_request_seconds", "HTTP request latency in seconds", ["method", "route"])

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def route_template(request: Request) -> str:
    """The full route template, e.g. ``/api/v1/cameras/{camera_id}``, which keeps metric labels bounded.

    Included routers are nested, so the matched route only knows its own part of the path; the prefix is
    recovered from the request path by filling the template with the request's path parameters.
    """
    route = request.scope.get("route")
    template: str | None = getattr(route, "path_format", None)
    if template is None:
        return "unmatched"
    path = request.url.path
    try:
        concrete = template.format(**request.path_params)
    except (KeyError, IndexError, ValueError):
        return template
    return path[: len(path) - len(concrete)] + template if path.endswith(concrete) else template


async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    route = route_template(request)
    REQUESTS.labels(request.method, route, str(response.status_code)).inc()
    LATENCY.labels(request.method, route).observe(elapsed)
    response.headers["X-Request-ID"] = request_id
    response.headers.update(SECURITY_HEADERS)
    if route not in {"/health", "/metrics"}:
        logger.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "route": route,
                "status": response.status_code,
                "ms": round(elapsed * 1000, 2),
            },
        )
    return response
