import subprocess
from contextlib import asynccontextmanager

import asyncpg
import httpx
import pytest

from main import app
from routes.moderation import database
from services import audit


@pytest.fixture(scope="session")
def dsn(tmp_path_factory):
    import pgserver

    server = pgserver.get_server(tmp_path_factory.mktemp("pg"))
    try:
        url = server.get_uri()
        subprocess.run(
            ["pgmigrate", "-d", "db", "-c", url, "-t", "latest", "migrate"], check=True
        )
        yield url
    finally:
        server.cleanup()


@pytest.fixture
async def db(dsn):
    conn = await asyncpg.connect(dsn)
    tx = conn.transaction()
    await tx.start()

    @asynccontextmanager
    async def acquire():
        yield conn

    app.dependency_overrides[database] = lambda: acquire
    try:
        yield conn
    finally:
        app.dependency_overrides.pop(database)
        await tx.rollback()
        await conn.close()


@pytest.fixture(autouse=True)
def audit_file(tmp_path, monkeypatch):
    path = tmp_path / "predictions.jsonl"
    monkeypatch.setattr(audit, "AUDIT_LOG", path)
    return path


@pytest.fixture
async def client(db):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    ) as client:
        yield client


@pytest.fixture
async def ad_id(db):
    from repositories.ads import Items, Users

    seller = await Users(db).create("Анна", "Власова", False)
    return await Items(db).create(seller, "Стул", "Берёза", 1, 0)


@pytest.fixture
def acquire(db):
    return app.dependency_overrides[database]()


@pytest.fixture(autouse=True)
def fast_model(monkeypatch):
    import settings

    monkeypatch.setattr(settings, "MODEL_DELAY_MIN_S", 0.0)
    monkeypatch.setattr(settings, "MODEL_DELAY_MAX_S", 0.0)
    monkeypatch.setattr(settings, "MODEL_FAILURE_RATE", 0)


@pytest.fixture(autouse=True)
def mocked_cache():
    from unittest.mock import AsyncMock

    from routes.moderation import cache_store

    store = AsyncMock()
    store.read.return_value = (None, "")
    app.dependency_overrides[cache_store] = lambda: store
    yield store
    app.dependency_overrides.pop(cache_store)


@pytest.fixture
async def redis_cache(monkeypatch):
    import os
    from uuid import uuid4

    from clients.cache import cache_client
    from routes.moderation import cache_store

    prefix = f"test:{uuid4().hex}:"
    async with cache_client(
        os.getenv("TEST_REDIS_URL", "redis://127.0.0.1:6379/15"), prefix
    ) as cache:
        await cache.client.ping()
        monkeypatch.setitem(app.dependency_overrides, cache_store, lambda: cache)
        try:
            yield cache
        finally:
            keys = [k async for k in cache.client.scan_iter(match=prefix + "*")]
            if keys:
                await cache.client.delete(*keys)
