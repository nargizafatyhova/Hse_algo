from contextlib import asynccontextmanager

import asyncpg

import settings


class DatabaseBusy(OSError):
    pass


@asynccontextmanager
async def database_pool():
    async with asyncpg.create_pool(
        settings.DATABASE_URL,
        min_size=0,
        max_size=settings.DATABASE_POOL_SIZE,
        command_timeout=5,
        timeout=2,
    ) as pool:

        @asynccontextmanager
        async def acquire():
            try:
                conn = await pool.acquire(timeout=settings.DATABASE_ACQUIRE_TIMEOUT_S)
            except (OSError, asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
                raise DatabaseBusy("PostgreSQL connection unavailable") from exc
            try:
                yield conn
            finally:
                await pool.release(conn, timeout=2)

        yield acquire
