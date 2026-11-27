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

SLOW_SECONDS = 1.0
HSTS = "max-age=31536000; includeSubDomains"  # sent only over HTTPS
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
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = HSTS
    # the dashboard polls several routes every second: successful reads go to DEBUG, so the console shows
    # changes, errors and slow calls; Prometheus (/metrics) still counts every request
    routine = request.method in {"GET", "HEAD"} and response.status_code < 400 and elapsed < SLOW_SECONDS  # noqa: PLR2004
    if route not in {"/health", "/metrics"}:
        logger.log(
            logging.DEBUG if routine else logging.INFO,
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


async def access_control(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """Sign-in and roles (``backend.security.auth.required_role``) plus the audit log for every change."""
    from fastapi.responses import JSONResponse  # noqa: PLC0415

    from backend.security.auth import COOKIE, RANK, required_role  # noqa: PLC0415

    state = request.app.state
    if not getattr(state, "auth_enabled", False):
        request.state.session = None
        return await call_next(request)
    session = state.sessions.read(request.cookies.get(COOKIE))
    if session is not None and state.users.role_of(session.username) is None:
        session = None  # user removed since the cookie was issued
    if session is not None:
        live_role = state.users.role_of(session.username)
        if live_role != session.role:  # role changed since sign-in: use the current one
            from dataclasses import replace  # noqa: PLC0415

            session = replace(session, role=live_role)
    request.state.session = session
    needed = required_role(request.method, request.url.path)
    token = getattr(state, "metrics_token", "")
    if needed is not None and token and request.url.path == "/metrics" and request.method == "GET":
        import hmac  # noqa: PLC0415

        given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        if hmac.compare_digest(given.encode(), token.encode()):
            needed = None  # Prometheus scrape with the metrics token
    if needed is not None:
        if session is None:
            return JSONResponse({"detail": "Sign in first"}, status_code=401)
        if RANK[session.role] < RANK[needed]:
            return JSONResponse({"detail": f"Needs the {needed.value} role"}, status_code=403)
    response = await call_next(request)
    if request.method not in {"GET", "HEAD", "OPTIONS"} and not request.url.path.startswith("/api/v1/auth/"):
        state.audit.record(
            session.username if session else "anonymous",
            f"{request.method} {route_template(request)}",
            request.url.path,
            {"status": response.status_code},
        )
    return response
