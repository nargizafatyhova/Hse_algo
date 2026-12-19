from contextlib import asynccontextmanager

import asyncpg

import settings


@asynccontextmanager
async def database_pool():
    async with asyncpg.create_pool(
        settings.DATABASE_URL, min_size=0, max_size=10, command_timeout=5, timeout=2
    ) as pool:
        yield pool.acquire
