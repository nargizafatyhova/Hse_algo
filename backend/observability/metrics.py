"""Low-cardinality metrics shared by the HTTP, worker and relay processes."""

from prometheus_client import REGISTRY, Counter, Gauge, Histogram

import settings

# Redis hits take a few milliseconds. Include the latency SLO threshold and
# enough buckets up to 6 s to distinguish slow model calls from their 3 s timeout.
BUCKETS = (
    0.001,
    0.0025,
    0.005,
    0.01,
    0.025,
    0.05,
    0.1,
    0.15,
    0.2,
    0.25,
    0.3,
    0.35,
    0.4,
    0.5,
    0.75,
    1,
    1.5,
    2,
    2.5,
    3,
    4,
    5,
    6,
    8,
    10,
)
requests = Counter(
    "http_requests_total",
    "Responses by route and HTTP code",
    ("method", "path", "status"),
)
latency = Histogram(
    "http_request_duration_seconds",
    "Time to send response",
    ("method", "path"),
    buckets=BUCKETS,
)
inflight = Gauge("http_in_flight_requests", "HTTP requests being handled")
predictions = Counter("model_predictions_total", "Outcomes of model calls", ("result",))
model_time = Histogram(
    "model_prediction_duration_seconds", "Duration of a model call", buckets=BUCKETS
)
model_active = Gauge("model_in_flight", "Model calls occupying a slot")
rejected = Counter("model_rejected_total", "Requests denied by the model bulkhead")
cache = Counter(
    "cache_requests_total", "Lookups plus Redis operation failures", ("result",)
)
messages = Counter(
    "moderation_messages_total", "Outcomes of consumed records", ("status",)
)
retries = Counter("moderation_retries_total", "Worker retries of transient failures")
dlq = Counter("moderation_dlq_total", "Acknowledged dead letters")
e2e = Histogram(
    "moderation_task_e2e_seconds",
    "Time from task creation to durable terminal state",
    buckets=(*BUCKETS, 15, 30, 60, 120, 300, 600, 1200, 3600),
)
unpublished = Gauge("outbox_unpublished", "Outbox records waiting for publication")
oldest = Gauge(
    "outbox_oldest_unpublished_age_seconds", "Age of the oldest waiting record"
)
for result in ("violation", "ok", "timeout", "error"):
    predictions.labels(result)
for result in ("hit", "miss", "error"):
    cache.labels(result)
for state in ("completed", "failed", "duplicate"):
    messages.labels(state)


capacity = Gauge("model_concurrency_limit", "Configured slots (zero means unlimited)")
capacity.set(settings.MODEL_MAX_CONCURRENCY)


class CpuTime:
    # The stock process collector reads /proc, which is absent on macOS.
    def collect(self):
        from time import process_time

        from prometheus_client.core import CounterMetricFamily

        yield CounterMetricFamily(
            "service_cpu_seconds", "Process CPU time", value=process_time()
        )


REGISTRY.register(CpuTime())
