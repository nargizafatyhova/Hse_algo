import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from aiokafka import TopicPartition

from jobs import moderation_worker as worker
from jobs.moderation_monitor import report


@pytest.mark.parametrize("attempt,base", list(enumerate([0.25, 0.5, 1, 2, 4, 4, 4, 4])))
def test_backoff(attempt, base):
    for _ in range(15):
        assert base <= worker.backoff_delay(attempt) <= base + 0.1


async def test_database_outage():
    result = await report(Mock(side_effect=ConnectionError("db unavailable")))
    assert result["ok"] is False and "db unavailable" in result["error"]


def invalid():
    return SimpleNamespace(
        topic="moderation.requests", partition=0, offset=13, key=b"3", value=b"bad json"
    )


async def test_invalid_payload():
    producer = AsyncMock()
    assert await worker.handle_with_retry(Mock(), producer, invalid()) == "failed"
    details = json.loads(producer.send_and_wait.await_args.kwargs["value"])
    assert (
        details["error_type"] == "PermanentModerationError" and details["attempts"] == 1
    )


async def test_dlq_failure_does_not_commit():
    consumer = AsyncMock()
    producer = AsyncMock()
    consumer.getone.return_value = invalid()
    producer.send_and_wait.side_effect = ConnectionError()
    with pytest.raises(ConnectionError):
        await worker.consume(Mock(), consumer, producer, asyncio.Event())
    consumer.commit.assert_not_awaited()


async def test_finish_record_before_stop():
    stop = asyncio.Event()
    consumer = AsyncMock()
    message = invalid()
    consumer.getone.return_value = message

    async def finish(*args):
        stop.set()
        consumer.commit.assert_not_awaited()
        return "completed"

    with patch.object(worker, "handle_with_retry", side_effect=finish):
        await worker.consume(Mock(), consumer, AsyncMock(), stop)
    consumer.getone.assert_awaited_once()
    consumer.commit.assert_awaited_once_with({TopicPartition(message.topic, 0): 14})
