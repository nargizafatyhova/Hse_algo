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
