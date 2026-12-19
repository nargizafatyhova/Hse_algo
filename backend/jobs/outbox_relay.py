"""Forward one record at a time. A broker acknowledgement is required before commit."""

import asyncio
import logging

import asyncpg
from aiokafka.errors import KafkaError
from prometheus_client import start_http_server

import settings
from clients.kafka import exit_event, pause, publisher
from clients.postgres import database_pool
from observability import metrics
from observability.tracing import configure, trace_id
from repositories.tasks import Outbox

logger = logging.getLogger(__name__)


async def publish_one(acquire, producer):
    token = None
    try:
        async with acquire() as conn, conn.transaction():
            messages = Outbox(conn)
            message = await messages.next_message()
            if message is None:
                return False
            token = trace_id.set(message["trace_id"])
            async with asyncio.timeout(10):
                await producer.send_and_wait(
                    message["topic"],
                    key=message["key"].encode(),
                    value=message["payload"].encode(),
                    headers=[("trace_id", trace_id.get().encode())],
                )
            await messages.mark_published(message["event_id"])
        logger.info("Published event %s", message["event_id"])
        return True
    finally:
        if token is not None:
            trace_id.reset(token)


async def collect(acquire):
    async with acquire() as conn:
        row = await conn.fetchrow("""SELECT count(*) AS total,
            coalesce(extract(epoch FROM clock_timestamp()-min(created_at)),0)::float8 AS age
            FROM outbox WHERE published_at IS NULL""")
    metrics.unpublished.set(row["total"])
    metrics.oldest.set(max(0, row["age"]))


async def monitor(acquire, stop):
    while not stop.is_set():
        try:
            await collect(acquire)
        except (OSError, asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
            logger.warning("Could not sample outbox: %s", exc)
        await pause(stop, 1)


async def main():
    start_http_server(settings.RELAY_METRICS_PORT, addr=settings.METRICS_HOST)
    stop = exit_event()
    async with database_pool() as acquire, asyncio.TaskGroup() as tasks:
        tasks.create_task(monitor(acquire, stop))
        while not stop.is_set():
            try:
                async with publisher() as producer:
                    while not stop.is_set():
                        if not await publish_one(acquire, producer):
                            await pause(stop, 0.2)
            except (
                KafkaError,
                OSError,
                asyncpg.PostgresError,
                asyncpg.InterfaceError,
            ) as exc:
                logger.warning("Relay will reconnect: %s", exc)
                await pause(stop, 1)


if __name__ == "__main__":
    configure("relay")
    asyncio.run(main())
