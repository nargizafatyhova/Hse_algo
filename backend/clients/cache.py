"""Redis keys belong to this service. Write only if the key has not been invalidated."""

import json
import logging
from contextlib import asynccontextmanager
from uuid import uuid4

from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from redis.exceptions import RedisError

import settings
from observability import metrics

logger = logging.getLogger(__name__)

# A worker or /close can invalidate a key while a cache miss computes its answer.
# Read a version with the value, then atomically compare it before publishing.
STORE = """
if (redis.call('GET', KEYS[2]) or '') ~= ARGV[1] then return 0 end
redis.call('SET', KEYS[1], ARGV[2], 'EX', ARGV[3])
return 1
"""
INVALIDATE = """
for i = 1, #KEYS, 2 do
    redis.call('DEL', KEYS[i])
    redis.call('SET', KEYS[i+1], ARGV[1], 'EX', 600)
end
return #KEYS / 2
"""


class PredictionCache:
    def __init__(self, client, prefix="moderation:v1:"):
        self.client = client
        self.prefix = prefix

    def keys(self, key):
        name = self.prefix + key
        return name, name + ":version"

    async def read(self, key):
        try:
            raw, version = await self.client.mget(self.keys(key))
            value = json.loads(raw) if raw is not None else None
            metrics.cache.labels("hit" if value is not None else "miss").inc()
            return value, version or ""
        except (RedisError, OSError, ValueError) as exc:
            metrics.cache.labels("error").inc()
            logger.warning("Cache read failed: %s", exc)
            return None, None

    async def write(self, key, value, version, ttl):
        if version is None:
            return False
        try:
            return bool(
                await self.client.eval(
                    STORE, 2, *self.keys(key), version, json.dumps(value), ttl
                )
            )
        except (RedisError, OSError) as exc:
            metrics.cache.labels("error").inc()
            logger.warning("Cache write failed: %s", exc)
            return False

    async def delete(self, *keys):
        if not keys:
            return
        try:
            names = [name for key in keys for name in self.keys(key)]
            await self.client.eval(INVALIDATE, len(names), *names, uuid4().hex)
        except (RedisError, OSError) as exc:
            metrics.cache.labels("error").inc()
            logger.warning("Cache invalidation failed: %s", exc)


@asynccontextmanager
async def cache_client(url=None, prefix="moderation:v1:"):
    async with Redis.from_url(
        url or settings.REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=0.15,
        socket_timeout=0.15,
        retry=Retry(NoBackoff(), 0),
    ) as client:
        yield PredictionCache(client, prefix)
