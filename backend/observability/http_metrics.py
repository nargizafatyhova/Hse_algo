import logging
from time import perf_counter

from starlette.datastructures import Headers, MutableHeaders

from observability import metrics
from observability.tracing import request_id, trace_id

logger = logging.getLogger(__name__)


class HttpMetrics:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        trace = request_id(Headers(scope=scope).get("X-Request-ID"))
        token = trace_id.set(trace)
        scope.setdefault("state", {})["trace_id"] = trace
        track = scope["path"] not in {"/metrics", "/health/live", "/health/ready"}
        method = scope["method"]
        start = perf_counter()
        status = 500
        sent_at = None
        if track:
            metrics.inflight.inc()

        async def respond(message):
            nonlocal status, sent_at
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = trace
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                sent_at = perf_counter()

        try:
            await self.app(scope, receive, respond)
        except Exception:
            status = 500
            raise
        finally:
            try:
                if track:
                    path = getattr(scope.get("route"), "path", "unmatched")
                    elapsed = (sent_at or perf_counter()) - start
                    metrics.inflight.dec()
                    metrics.requests.labels(method, path, str(status)).inc()
                    metrics.latency.labels(method, path).observe(elapsed)
                    logger.info("%s %s %s %.4fs", method, path, status, elapsed)
            finally:
                trace_id.reset(token)
