from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from jobs.moderation_worker import handle_with_retry
from repositories.predictions import Predictions
from repositories.tasks import Tasks


@pytest.mark.parametrize("value", [True, False])
async def test_hit_skips_database_and_model(mocked_cache, value):
    mocked_cache.read.return_value = (value, "version")
    acquire, compute = Mock(), AsyncMock()
    assert await Predictions(acquire, mocked_cache).for_item(25, compute) is value
    mocked_cache.read.assert_awaited_once_with("item:25")
    acquire.assert_not_called()
    compute.assert_not_awaited()
    mocked_cache.write.assert_not_awaited()


async def test_item_miss(mocked_cache):
    acquire, compute = Mock(), AsyncMock(return_value=False)
    assert await Predictions(acquire, mocked_cache).for_item(17, compute) is False
    compute.assert_awaited_once_with(acquire, 17)
    mocked_cache.write.assert_awaited_once_with("item:17", False, "", 60)


async def test_task_hit(mocked_cache):
    task = {
        "task_id": 1,
        "status": "completed",
        "is_violation": False,
        "error_message": None,
    }
    mocked_cache.read.return_value = (task, "")
    acquire = Mock()
    assert await Predictions(acquire, mocked_cache).for_task(1) == task
    acquire.assert_not_called()
    mocked_cache.write.assert_not_awaited()


@pytest.mark.parametrize(
    "status,ttl", [("pending", 1), ("completed", 300), ("failed", 300)]
)
async def test_task_miss(mocked_cache, status, ttl):
    @asynccontextmanager
    async def acquire():
        yield Mock()

    task = {"task_id": 42, "status": status}
    with patch.object(Tasks, "get", new=AsyncMock(return_value=task)) as get:
        assert await Predictions(acquire, mocked_cache).for_task(42) == task
        get.assert_awaited_once_with(42)
    mocked_cache.write.assert_awaited_once_with("task:42", task, "", ttl)


@pytest.mark.integration
async def test_storage_and_race(redis_cache):
    key = "item:101"
    assert await redis_cache.read(key) == (None, "")
    assert await redis_cache.write(key, False, "", 60)
    assert 0 < await redis_cache.client.ttl(redis_cache.keys(key)[0]) <= 60
    value, version = await redis_cache.read(key)
    assert value is False
    await redis_cache.delete(key)
    assert not await redis_cache.write(key, True, version, 60)
    value, version = await redis_cache.read(key)
    assert value is None
    assert await redis_cache.write(key, True, version, 60)
    assert (await redis_cache.read(key))[0] is True


@pytest.mark.integration
async def test_end_to_end_close(db, client, ad_id, acquire, redis_cache):
    body = {"item_id": ad_id}
    assert (await client.post("/simple_predict", json=body)).json() is True
    assert (await redis_cache.read(f"item:{ad_id}"))[0] is True
    with patch(
        "services.moderation.simple_predict", side_effect=AssertionError("miss")
    ):
        assert (await client.post("/simple_predict", json=body)).json() is True
    event = await Tasks(db).enqueue(ad_id)
    path = f"/moderation_result/{event.task_id}"
    assert (await client.get(path)).json()["status"] == "pending"
    message = SimpleNamespace(
        value=event.model_dump_json().encode(),
        key=str(ad_id).encode(),
        topic="moderation.requests",
        partition=0,
        offset=0,
    )
    assert (
        await handle_with_retry(acquire, AsyncMock(), message, redis_cache)
        == "completed"
    )
    assert (await redis_cache.read(f"task:{event.task_id}"))[0] is None
    assert (await client.get(path)).json()["status"] == "completed"
    assert (await redis_cache.read(f"task:{event.task_id}"))[0]["status"] == "completed"
    assert (await client.post("/close", json=body)).json() == {
        **body,
        "is_closed": True,
    }
    assert await db.fetchval("SELECT is_closed FROM advertisements WHERE id=$1", ad_id)
    assert (
        await db.fetchval(
            "SELECT count(*) FROM moderation_results WHERE item_id=$1", ad_id
        )
        == 0
    )
    assert (await redis_cache.read(f"item:{ad_id}"))[0] is None
    assert (await redis_cache.read(f"task:{event.task_id}"))[0] is None
    assert (await client.get(path)).status_code == 404
    assert (await client.post("/simple_predict", json=body)).status_code == 404
    assert (await client.post("/async_predict", json=body)).status_code == 404
    assert (await client.post("/close", json=body)).status_code == 200


@pytest.mark.integration
async def test_close_validates(client):
    for iid, status in [(-1, 400), (True, 400), (2**63, 400), (2**63 - 1, 404)]:
        assert (
            await client.post("/close", json={"item_id": iid})
        ).status_code == status


@pytest.mark.integration
async def test_close_cancels_pending_work(db, client, ad_id, acquire, mocked_cache):
    events = [await Tasks(db).enqueue(ad_id) for _ in range(2)]
    assert (await client.post("/close", json={"item_id": ad_id})).status_code == 200
    mocked_cache.delete.assert_awaited_once()
    assert set(mocked_cache.delete.await_args.args) == {
        f"item:{ad_id}",
        *(f"task:{e.task_id}" for e in events),
    }
    assert not await Tasks(db).finish(events[0], result=True)
    assert not await Tasks(db).pending(events[1])
    assert await db.fetchval("SELECT count(*) FROM moderation_results") == 0
