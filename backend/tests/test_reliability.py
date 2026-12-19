import asyncio
import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

import httpx
import pytest
from prometheus_client import REGISTRY
from redis.exceptions import ConnectionError as RedisDown

import settings
from clients.cache import PredictionCache
from clients.postgres import DatabaseBusy
from jobs import moderation_worker as worker
from jobs import outbox_relay as relay
from main import app
from models.ads import Event
from observability.tracing import trace_id
from repositories.tasks import Tasks
from routes.moderation import cache_store, database
from services import moderation
from services.model import Model, ModelTimeout
from tests.test_api import DATA


def value(name, **labels):
    return REGISTRY.get_sample_value(name, labels) or 0


def count(route, status, method="GET"):
    return value("http_requests_total", method=method, path=route, status=str(status))


@pytest.fixture
def fake_db(monkeypatch):
    conn = AsyncMock()
    conn.fetchrow.return_value = DATA

    @asynccontextmanager
    async def acquire():
        yield conn

    monkeypatch.setitem(app.dependency_overrides, database, lambda: acquire)
    return conn


@pytest.fixture
async def api(fake_db):
    async with httpx.AsyncClient(
        base_url="http://test",
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
    ) as client:
        yield client


async def test_route_labels(api, fake_db):
    fake_db.fetchrow.return_value = None
    path = "/moderation_result/{task_id}"
    before = count(path, 404)
    for i in (1, 2):
        assert (await api.get(f"/moderation_result/{i}")).status_code == 404
        assert count(f"/moderation_result/{i}", 404) == 0
    assert count(path, 404) == before + 2
    before = count("unmatched", 404)
    assert (await api.get("/no-such-path/23")).status_code == 404
    assert count("unmatched", 404) == before + 1


async def test_exception_keeps_metrics(api, monkeypatch):
    before = count("/predict", 500, "POST")
    active = value("http_in_flight_requests")
    monkeypatch.setattr(
        moderation, "predict", AsyncMock(side_effect=RuntimeError("private"))
    )
    r = await api.post("/predict", json=DATA, headers={"X-Request-ID": "check-error"})
    assert r.status_code == 500 and "private" not in r.text
    assert r.headers["X-Request-ID"] == "check-error"
    assert value("http_in_flight_requests") == active
    assert count("/predict", 500, "POST") == before + 1


@pytest.mark.parametrize(
    "url,body", [("/predict", DATA), ("/simple_predict", {"item_id": 2})]
)
async def test_timeout(api, monkeypatch, url, body):
    monkeypatch.setattr(settings, "MODEL_DELAY_MIN_S", 0.04)
    monkeypatch.setattr(settings, "MODEL_DELAY_MAX_S", 0.04)
    monkeypatch.setattr(settings, "MODEL_TIMEOUT_S", 0.002)
    before = value("model_predictions_total", result="timeout")
    active = value("model_in_flight")
    r = await api.post(url, json=body)
    assert r.status_code == 503 and "/async_predict" in r.text
    assert value("model_predictions_total", result="timeout") == before + 1
    assert value("model_in_flight") == active


async def test_injected_failure(api, monkeypatch):
    monkeypatch.setattr(settings, "MODEL_FAILURE_RATE", 1)
    before = value("model_predictions_total", result="error")
    assert (await api.post("/predict", json=DATA)).status_code == 503
    assert value("model_predictions_total", result="error") == before + 1


async def test_bulkhead_rejects_and_recovers(api, monkeypatch):
    model = Model(1)
    monkeypatch.setattr(settings, "MODEL_QUEUE_TIMEOUT_S", 0.003)
    monkeypatch.setattr(moderation, "predict", model.predict)
    before = value("model_rejected_total")
    async with model.slots:
        r = await api.post("/predict", json=DATA)
    assert r.status_code == 503 and int(r.headers["Retry-After"]) > 0
    assert value("model_rejected_total") == before + 1
    assert (await api.post("/predict", json=DATA)).status_code == 200


@pytest.mark.parametrize("operation", ["mget", "eval"])
async def test_cache_outage(api, monkeypatch, operation, fake_db):
    client = AsyncMock()
    client.mget.return_value = (None, None)
    getattr(client, operation).side_effect = RedisDown("unavailable")
    monkeypatch.setitem(
        app.dependency_overrides, cache_store, lambda: PredictionCache(client)
    )
    before = value("cache_requests_total", result="error")
    response = await api.post("/simple_predict", json={"item_id": 2})
    assert response.status_code == 200 and response.json() is True
    fake_db.fetchrow.assert_awaited_once()
    assert value("cache_requests_total", result="error") == before + 1


@pytest.mark.parametrize(
    "db_down,redis_down,code,state",
    [
        (False, False, 200, "ready"),
        (False, True, 200, "degraded"),
        (True, False, 503, "unavailable"),
        (True, True, 503, "unavailable"),
    ],
)
async def test_health(api, fake_db, mocked_cache, db_down, redis_down, code, state):
    if db_down:
        fake_db.fetchval.side_effect = TimeoutError()
    if redis_down:
        mocked_cache.client.ping.side_effect = RedisDown("offline")
    assert (await api.get("/health/live")).status_code == 200
    fake_db.fetchval.assert_not_called()
    mocked_cache.client.ping.assert_not_called()
    response = await api.get("/health/ready")
    assert response.status_code == code and response.json()["status"] == state
    if state != "ready":
        assert response.json()["dependency"] == ("postgresql" if db_down else "redis")
    assert (await api.get("/metrics")).status_code == 200
    for path, status in [
        ("/health/live", 200),
        ("/health/ready", code),
        ("/metrics", 200),
    ]:
        assert count(path, status) == 0


async def test_pool_timeout(api, monkeypatch):
    exhausted = Mock(side_effect=DatabaseBusy("no connection"))
    monkeypatch.setitem(app.dependency_overrides, database, lambda: exhausted)
    assert (await api.post("/simple_predict", json={"item_id": 2})).status_code == 503


async def test_trace_is_scoped(api):
    first = await api.get("/", headers={"X-Request-ID": "example-12"})
    assert first.headers["x-request-id"] == "example-12"
    generated = (await api.get("/")).headers["x-request-id"]
    assert generated and generated != "example-12" and trace_id.get() == "-"
    assert "example-12" not in (await api.get("/metrics")).text


def record():
    event = Event(
        task_id=27, item_id=42, event_id=uuid4(), created_at=datetime.now(UTC)
    )
    return SimpleNamespace(
        value=event.model_dump_json().encode(),
        key=b"42",
        partition=2,
        offset=10,
        topic=settings.TOPIC,
        headers=[("trace_id", b"kafka-trace")],
    )


async def test_worker_timeout_and_dlq():
    @asynccontextmanager
    async def acquire():
        yield AsyncMock()

    message = record()
    before = value("moderation_retries_total"), value("moderation_dlq_total")
    producer = AsyncMock()
    with (
        patch.object(Tasks, "pending", return_value=True),
        patch.object(Tasks, "finish", return_value=True) as finish,
        patch.object(
            moderation, "simple_predict", side_effect=ModelTimeout("timeout")
        ) as model,
        patch.object(asyncio, "sleep", new=AsyncMock()),
    ):
        assert await worker.handle_with_retry(acquire, producer, message) == "failed"
    assert value("moderation_retries_total") == before[0] + 2
    assert value("moderation_dlq_total") == before[1] + 1
    assert model.await_count == 3
    finish.assert_awaited_once()
    assert (
        json.loads(producer.send_and_wait.await_args.kwargs["value"])["attempts"] == 3
    )


async def test_worker_uses_header():
    consumer = AsyncMock()
    consumer.getone.return_value = record()
    stop = asyncio.Event()

    async def check(*args):
        assert trace_id.get() == "kafka-trace"
        stop.set()
        return "completed"

    before = value("moderation_messages_total", status="completed")
    with patch.object(worker, "handle_with_retry", side_effect=check):
        await worker.consume(Mock(), consumer, AsyncMock(), stop)
    assert value("moderation_messages_total", status="completed") == before + 1
    assert trace_id.get() == "-"


@pytest.mark.integration
async def test_trace_in_outbox_and_relay(client, ad_id, db, acquire):
    response = await client.post(
        "/async_predict", json={"item_id": ad_id}, headers={"X-Request-ID": "id-33"}
    )
    assert response.headers["x-request-id"] == "id-33"
    assert await db.fetchval("SELECT trace_id FROM outbox") == "id-33"
    producer = AsyncMock()
    await relay.collect(acquire)
    assert value("outbox_unpublished") == 1
    assert await relay.publish_one(acquire, producer)
    assert (
        dict(producer.send_and_wait.await_args.kwargs["headers"])["trace_id"]
        == b"id-33"
    )
    await relay.collect(acquire)
    assert (
        value("outbox_unpublished")
        == value("outbox_oldest_unpublished_age_seconds")
        == 0
    )
    assert trace_id.get() == "-"


async def test_demo_uses_live_api(api):
    page = await api.get("/demo")
    assert page.status_code == 200
    assert all(
        route in page.text
        for route in (
            "/async_predict",
            "/moderation_result/",
            "/simple_predict",
            "/metrics",
        )
    )
