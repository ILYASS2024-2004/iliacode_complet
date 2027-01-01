from contextvars import ContextVar
from time import monotonic
from uuid import uuid4

from starlette.responses import JSONResponse

from .technical_logging import ingress, request_id

resources = ContextVar("b6_resources", default=None)


def _route_template(scope) -> str:
    route = scope.get("route")
    path = getattr(route, "path", None)
    if isinstance(path, str) and path:
        return path
    raw_path = scope.get("path", "")
    # Never expose arbitrary unmatched paths as unbounded metric labels.
    if raw_path in {
        "/health",
        "/api/health",
        "/api/ready",
        "/api/status",
        "/api/provider/check",
        "/metrics",
    }:
        return raw_path
    return "unmatched"


class RequestContext:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        is_scrape = path == "/metrics"
        rid = str(uuid4())
        state = scope["app"].state
        metrics = getattr(state, "metrics", None)
        runtime = resources.set(state)
        token = request_id.set(rid)
        started_at = monotonic()
        clock = ingress.set(started_at)
        started = False
        status_code = 503

        if metrics is not None and not is_scrape:
            metrics.http_inflight_requests.inc()

        async def traced(message):
            nonlocal started, status_code
            if message["type"] == "http.response.start":
                started = True
                status_code = int(message.get("status", 500))
                message["headers"] = [
                    *message["headers"],
                    (b"x-request-id", rid.encode()),
                ]
            await send(message)

        try:
            await self.app(scope, receive, traced)
        except Exception:
            if started:
                raise
            await JSONResponse(
                {"detail": "Platform integration unavailable"}, status_code=500
            )(scope, receive, traced)
        finally:
            if metrics is not None and not is_scrape:
                elapsed = max(0.0, monotonic() - started_at)
                method = scope.get("method")
                if method not in {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}:
                    method = "OTHER"
                route = _route_template(scope)
                if status_code in (401, 403):
                    metrics.security_last.labels(kind=str(status_code)).set_to_current_time()
                metrics.http_inflight_requests.dec()
                metrics.http_requests_total.labels(
                    method=method, route=route, status=str(status_code)
                ).inc()
                metrics.http_request_duration_seconds.labels(
                    method=method, route=route
                ).observe(elapsed)
            resources.reset(runtime)
            ingress.reset(clock)
            request_id.reset(token)
