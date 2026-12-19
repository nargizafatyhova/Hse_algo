import asyncio

import asyncpg
from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from redis.exceptions import RedisError

from routes.moderation import Cache, ConnectionFactory

router = APIRouter()


@router.get("/metrics", include_in_schema=False)
async def prometheus():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.get("/health/live")
async def live():
    return {"status": "live"}


@router.get("/health/ready")
async def ready(acquire: ConnectionFactory, cache: Cache):
    try:
        async with asyncio.timeout(1), acquire() as conn:
            await conn.fetchval("SELECT 1")
    except (OSError, asyncpg.PostgresError, asyncpg.InterfaceError):
        return JSONResponse(
            {"status": "unavailable", "dependency": "postgresql"}, status_code=503
        )
    try:
        async with asyncio.timeout(0.35):
            await cache.client.ping()
    except (RedisError, OSError):
        return {"status": "degraded", "dependency": "redis"}
    return {"status": "ready"}
