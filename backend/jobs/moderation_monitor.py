import asyncio
import fcntl

import asyncpg

import settings
from clients.postgres import database_pool
from services.audit import append

QUERY = """
SELECT (SELECT count(*) FROM moderation_results WHERE status='pending') pending,
    (SELECT coalesce(extract(epoch FROM now()-min(created_at)),0)::float8
        FROM moderation_results WHERE status='pending') pending_age_s,
    (SELECT count(*) FROM outbox WHERE published_at IS NULL) unpublished,
    (SELECT coalesce(extract(epoch FROM now()-min(created_at)),0)::float8
        FROM outbox WHERE published_at IS NULL) unpublished_age_s,
    (SELECT count(*) FROM moderation_results
        WHERE status='failed' AND processed_at >= now()-interval '1 hour') failed_last_hour
"""


async def report(acquire):
    try:
        async with acquire() as conn:
            row = await conn.fetchrow(QUERY)
            return dict(row, alert=row["pending_age_s"] > 600, ok=True)
    except (asyncpg.PostgresError, asyncpg.InterfaceError, OSError, ValueError) as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


async def main():
    settings.LOGS.mkdir(parents=True, exist_ok=True)
    with (settings.LOGS / "moderation_monitor.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        async with database_pool() as acquire:
            append(settings.LOGS / "moderation_monitor.log", await report(acquire))


if __name__ == "__main__":
    asyncio.run(main())
