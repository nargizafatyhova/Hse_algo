import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import asyncpg
import pytest

import settings
from jobs import moderation_worker as worker
from jobs.moderation_monitor import report
from jobs.outbox_cleanup import LOCK_ID, cleanup
from jobs.outbox_relay import publish_one
from repositories.tasks import Tasks
from services import audit, moderation

pytestmark = pytest.mark.integration


@pytest.fixture
async def event(db, ad_id):
    return await Tasks(db).enqueue(ad_id)


@pytest.fixture
def message(event):
    return SimpleNamespace(
        topic=settings.TOPIC,
        partition=1,
        offset=30,
        key=str(event.item_id).encode(),
        value=event.model_dump_json().encode(),
    )


async def test_create(client, db, ad_id):
    response = await client.post("/async_predict", json={"item_id": ad_id})
    assert response.status_code == 200
    task = response.json()
    assert task == {"status": "pending", "task_id": task["task_id"]}
    outbox = await db.fetchrow("SELECT * FROM outbox")
    assert outbox["key"] == str(ad_id) and outbox["topic"] == settings.TOPIC
    payload = json.loads(outbox["payload"])
    assert payload["event_id"] == str(outbox["event_id"])
    assert (
        payload["task_id"] == task["task_id"]
        and payload["item_id"] == ad_id
        and payload["created_at"]
    )
    assert outbox["published_at"] is None


@pytest.mark.parametrize(
    "payload,expected",
    [
        ({"item_id": 2**63 - 1}, 404),
        ({}, 400),
        ({"item_id": 1.0}, 400),
        ({"item_id": 0}, 400),
        ({"item_id": True}, 400),
        ({"item_id": -10}, 400),
        ({"item_id": 2**63}, 400),
    ],
)
async def test_bad_input(client, db, payload, expected):
    assert (await client.post("/async_predict", json=payload)).status_code == expected
    assert await db.fetchval("SELECT count(*) FROM moderation_results") == 0


@pytest.mark.parametrize(
    "task_id,expected",
    [(-1, 400), (0, 400), ("abc", 400), (2**63, 400), (2**63 - 1, 404)],
)
async def test_bad_task_id(client, task_id, expected):
    assert (await client.get(f"/moderation_result/{task_id}")).status_code == expected


@pytest.mark.parametrize(
    "status,result,error",
    [
        ("pending", None, None),
        ("completed", False, None),
        ("failed", None, "unavailable"),
    ],
)
async def test_status(db, client, event, status, result, error):
    if status != "pending":
        await Tasks(db).finish(event, result, error)
    response = await client.get(f"/moderation_result/{event.task_id}")
    assert response.status_code == 200
    assert response.json() == {
        "task_id": event.task_id,
        "status": status,
        "is_violation": result,
        "error_message": error,
    }


async def test_atomic_enqueue(db, ad_id):
    await db.execute("ALTER TABLE outbox ADD CONSTRAINT simulate_failure CHECK (false)")
    with pytest.raises(asyncpg.CheckViolationError):
        await Tasks(db).enqueue(ad_id)
    assert not await db.fetchval("SELECT EXISTS(SELECT FROM moderation_results)")


async def test_relay(acquire, db, event):
    producer = AsyncMock()
    producer.send_and_wait.side_effect = OSError("not connected")
    with pytest.raises(OSError):
        await publish_one(acquire, producer)
    assert await db.fetchval("SELECT published_at FROM outbox") is None
    producer.send_and_wait.side_effect = None
    assert await publish_one(acquire, producer)
    assert not await publish_one(acquire, producer)
    assert await db.fetchval("SELECT published_at FROM outbox") is not None
    args = producer.send_and_wait.await_args
    assert (
        args.args == (settings.TOPIC,)
        and args.kwargs["key"] == str(event.item_id).encode()
    )
    assert json.loads(args.kwargs["value"]) == event.model_dump(mode="json")
    assert producer.send_and_wait.await_count == 2


async def test_duplicate(acquire, db, message, event):
    with patch.object(
        moderation, "simple_predict", new=AsyncMock(return_value=False)
    ) as model:
        assert (
            await worker.handle_with_retry(acquire, AsyncMock(), message) == "completed"
        )
        assert (
            await worker.handle_with_retry(acquire, AsyncMock(), message) == "duplicate"
        )
        model.assert_awaited_once_with(acquire, event.item_id)
    assert await db.fetchval("SELECT count(*) FROM processed_events") == 1
    assert (await Tasks(db).get(event.task_id))["is_violation"] is False


@pytest.mark.parametrize(
    "scenario,status,attempts",
    [
        ("recover", "completed", 3),
        ("permanent", "failed", 1),
        ("temporary", "failed", 3),
    ],
)
async def test_retries(acquire, db, message, event, scenario, status, attempts):
    temp = worker.TemporaryModerationError("busy")
    perm = worker.PermanentModerationError("gone")
    actions = {
        "recover": [temp, temp, True],
        "permanent": [perm],
        "temporary": [temp] * 3,
    }
    producer = AsyncMock()
    with (
        patch.object(
            moderation, "simple_predict", new=AsyncMock(side_effect=actions[scenario])
        ) as model,
        patch.object(asyncio, "sleep", new=AsyncMock()) as wait,
    ):
        assert await worker.handle_with_retry(acquire, producer, message) == status
        assert model.await_count == attempts
        assert wait.await_count == attempts - 1
    result = await Tasks(db).get(event.task_id)
    assert result["status"] == status
    if status == "failed":
        args = producer.send_and_wait.await_args
        assert args.args == (settings.DLQ,) and args.kwargs["key"] == message.key
        detail = json.loads(args.kwargs["value"])
        assert detail["attempts"] == attempts and detail["original"] == json.loads(
            message.value
        )
        assert (
            detail["offset"] == message.offset
            and detail["partition"] == message.partition
        )
        assert detail["time"] and detail["topic"] == message.topic
        assert detail["error"] == result["error_message"] and detail["error_type"]
    else:
        producer.send_and_wait.assert_not_called()
        assert result["is_violation"] is True


async def test_deleted(db, acquire, message, event):
    await db.execute("DELETE FROM advertisements WHERE id=$1", event.item_id)
    assert await worker.handle_with_retry(acquire, AsyncMock(), message) == "failed"
    assert (await Tasks(db).get(event.task_id))["status"] == "failed"


async def test_monitor(db, acquire, event):
    await db.execute(
        "UPDATE moderation_results SET created_at=now()-interval '11 minutes'"
    )
    row = await report(acquire)
    assert row["alert"] and row["pending"] == row["unpublished"] == 1
    assert row["pending_age_s"] >= 660
    await Tasks(db).finish(event, error="storage")
    row = await report(acquire)
    assert not row["alert"] and row["failed_last_hour"] == 1


async def test_cleanup(db, dsn, event):
    await db.execute("UPDATE outbox SET published_at=now()-interval '2 days'")
    await Tasks(db).enqueue(event.item_id)
    await db.execute(
        "INSERT INTO processed_events VALUES($1,now()-interval '8 days'),($2,now())",
        uuid4(),
        uuid4(),
    )
    holder = await asyncpg.connect(dsn)
    try:
        await holder.execute("SELECT pg_advisory_lock($1)", LOCK_ID)
        assert not await cleanup(db)
        assert await db.fetchval("SELECT count(*) FROM outbox") == 2
    finally:
        await holder.close()
    assert await cleanup(db)
    assert await db.fetchval("SELECT count(*) FROM outbox") == 1
    assert await db.fetchval("SELECT count(*) FROM processed_events") == 1


async def test_audit(client, ad_id, audit_file):
    assert (
        await client.post("/simple_predict", json={"item_id": ad_id})
    ).status_code == 200
    data = json.loads(audit_file.read_text())
    assert (
        data["time"]
        and data["item_id"] == ad_id
        and data["result"] is True
        and data["route"] == "/simple_predict"
    )
    with patch.object(audit, "append", side_effect=OSError):
        assert (
            await client.post("/simple_predict", json={"item_id": ad_id})
        ).status_code == 200
