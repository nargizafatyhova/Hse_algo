import asyncio
import json
import logging
import random
from datetime import UTC, datetime

import asyncpg
from aiokafka import TopicPartition
from aiokafka.errors import KafkaError
from prometheus_client import start_http_server
from pydantic import ValidationError

import settings
from clients.cache import cache_client
from clients.kafka import exit_event, pause, publisher, subscriber
from clients.postgres import database_pool
from models.ads import Event
from observability import metrics
from observability.tracing import configure, request_id, trace_id
from repositories.tasks import MissingRecord, Tasks
from services import moderation
from services.model import ModelError

logger = logging.getLogger(__name__)


class TemporaryModerationError(Exception):
    """Повторяемая ошибка зависимости."""


class PermanentModerationError(Exception):
    """Задачу нельзя выполнить повтором того же сообщения."""


def backoff_delay(attempt: int) -> float:
    return min(0.25 * 2**attempt, 4.0) + random.uniform(0, 0.1)


def parse(message):
    try:
        event = Event.model_validate_json(message.value)
    except (ValidationError, TypeError) as exc:
        raise PermanentModerationError("Invalid event") from exc
    return event


def observe_result(event):
    elapsed = (datetime.now(UTC) - event.created_at).total_seconds()
    metrics.e2e.observe(max(0.0, elapsed))


async def process(acquire, event: Event, cache=None):
    try:
        async with acquire() as conn:
            if not await Tasks(conn).pending(event):
                logger.info("Skipping duplicate or cancelled task %s", event.task_id)
                return "duplicate"
        result = await moderation.simple_predict(acquire, event.item_id)
        async with acquire() as conn:
            saved = await Tasks(conn).finish(event, result=result)
        if saved:
            observe_result(event)
        if cache is not None:
            await cache.delete(f"task:{event.task_id}")
        return "completed" if saved else "duplicate"
    except ModelError as exc:
        raise TemporaryModerationError(str(exc)) from exc
    except MissingRecord as exc:
        raise PermanentModerationError("Item not found") from exc
    except (OSError, asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
        raise TemporaryModerationError("Database or model unavailable") from exc


async def dead_letter(acquire, producer, message, event, error, attempts, cache=None):
    try:
        original = json.loads(message.value)
    except (ValueError, TypeError):
        original = message.value.decode(errors="replace") if message.value else None
    details = {
        "original": original,
        "error_type": type(error).__name__,
        "error": str(error),
        "attempts": attempts,
        "time": datetime.now(UTC).isoformat(),
        "topic": message.topic,
        "partition": message.partition,
        "offset": message.offset,
    }
    async with asyncio.timeout(10):
        await producer.send_and_wait(
            settings.DLQ,
            key=message.key,
            headers=[("trace_id", trace_id.get().encode())],
            value=json.dumps(details, ensure_ascii=False).encode(),
        )
    metrics.dlq.inc()
    if event is not None:
        async with acquire() as conn:
            if await Tasks(conn).finish(event, error=str(error)):
                observe_result(event)
        if cache is not None:
            await cache.delete(f"task:{event.task_id}")
    logger.warning(
        "Message at %s:%s sent to DLQ after %s attempts",
        message.partition,
        message.offset,
        attempts,
    )


async def handle_with_retry(acquire, producer, message, cache=None):
    event = None
    for attempt in range(3):
        try:
            event = parse(message)
            if str(event.item_id).encode() != message.key:
                raise PermanentModerationError("Unexpected message key")
            return await process(acquire, event, cache)
        except TemporaryModerationError as exc:
            if attempt < 2:
                metrics.retries.inc()
                await asyncio.sleep(backoff_delay(attempt))
                continue
            error = exc
        except PermanentModerationError as exc:
            error = exc
        await dead_letter(acquire, producer, message, event, error, attempt + 1, cache)
        return "failed"


async def consume(acquire, consumer, producer, stop, cache=None):
    while not stop.is_set():
        try:
            async with asyncio.timeout(0.5):
                message = await consumer.getone()
        except TimeoutError:
            continue
        # Once a record has been delivered, SIGINT/SIGTERM only affect the next loop.
        raw = dict(getattr(message, "headers", []) or []).get("trace_id") or b""
        token = trace_id.set(request_id(raw.decode("ascii", errors="replace")))
        try:
            result = await handle_with_retry(acquire, producer, message, cache)
            metrics.messages.labels(result).inc()
            await consumer.commit(
                {TopicPartition(message.topic, message.partition): message.offset + 1}
            )
            logger.info(
                "Finished %s:%s (%s)", message.partition, message.offset, result
            )
        finally:
            trace_id.reset(token)


async def main():
    start_http_server(settings.WORKER_METRICS_PORT, addr=settings.METRICS_HOST)
    stop = exit_event()
    async with database_pool() as acquire, cache_client() as cache:
        while not stop.is_set():
            try:
                async with publisher() as producer, subscriber() as consumer:
                    await consume(acquire, consumer, producer, stop, cache)
            except (
                KafkaError,
                OSError,
                asyncpg.PostgresError,
                asyncpg.InterfaceError,
            ) as exc:
                # Rejoin from the committed offset. Never read past an unconfirmed DLQ write.
                logger.error("Worker will reconnect: %s", exc)
                await pause(stop, 1)


if __name__ == "__main__":
    configure("worker")
    asyncio.run(main())
