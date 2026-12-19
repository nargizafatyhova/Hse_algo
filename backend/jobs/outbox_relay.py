"""Forward one record at a time. A broker acknowledgement is required before commit."""

import asyncio
import logging

import asyncpg
from aiokafka.errors import KafkaError

from clients.kafka import exit_event, pause, publisher
from clients.postgres import database_pool
from repositories.tasks import Outbox

logger = logging.getLogger(__name__)


async def publish_one(acquire, producer):
    async with acquire() as conn, conn.transaction():
        messages = Outbox(conn)
        message = await messages.next_message()
        if message is None:
            return False
        async with asyncio.timeout(10):
            await producer.send_and_wait(
                message["topic"],
                key=message["key"].encode(),
                value=message["payload"].encode(),
            )
        await messages.mark_published(message["event_id"])
    logger.info("Published event %s", message["event_id"])
    return True


async def main():
    stop = exit_event()
    async with database_pool() as acquire:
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
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
