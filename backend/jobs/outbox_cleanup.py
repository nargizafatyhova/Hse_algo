import asyncio
import logging

from clients.postgres import database_pool

LOCK_ID = 649223105

logger = logging.getLogger(__name__)


async def cleanup(conn):
    if not await conn.fetchval("SELECT pg_try_advisory_lock($1)", LOCK_ID):
        return False
    try:
        async with conn.transaction():
            published = await conn.execute(
                "DELETE FROM outbox WHERE published_at < now()-interval '1 day'"
            )
            processed = await conn.execute(
                "DELETE FROM processed_events WHERE processed_at < now()-interval '7 days'"
            )
        logger.info("Outbox: %s, processed_events: %s", published, processed)
        return True
    finally:
        await conn.execute("SELECT pg_advisory_unlock($1)", LOCK_ID)


async def main():
    async with database_pool() as acquire, acquire() as conn:
        await cleanup(conn)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
