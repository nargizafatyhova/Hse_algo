from repositories.ads import Items
from repositories.tasks import MissingRecord, Tasks


class Predictions:
    # Короткий TTL ограничивает устаревание при изменениях объявления вне API.
    ITEM_TTL = 60
    # Завершённая задача неизменна до закрытия объявления. Короткий TTL pending
    # страхует от потери инвалидации, если Redis недоступен в момент записи воркером.
    RESULT_TTL = 300
    PENDING_TTL = 1

    def __init__(self, acquire, cache):
        self.acquire = acquire
        self.cache = cache

    async def for_item(self, item_id, predict):
        key = f"item:{item_id}"
        value, version = await self.cache.read(key)
        if value is not None:
            return value
        value = await predict(self.acquire, item_id)
        await self.cache.write(key, value, version, self.ITEM_TTL)
        return value

    async def for_task(self, task_id):
        key = f"task:{task_id}"
        value, version = await self.cache.read(key)
        if value is not None:
            return value
        async with self.acquire() as conn:
            value = await Tasks(conn).get(task_id)
        ttl = self.PENDING_TTL if value["status"] == "pending" else self.RESULT_TTL
        await self.cache.write(key, value, version, ttl)
        return value

    async def close(self, item_id):
        async with self.acquire() as conn, conn.transaction():
            if not await Items(conn).close(item_id):
                raise MissingRecord("Item not found")
            ids = await Tasks(conn).delete_for_item(item_id)
        await self.cache.delete(
            f"item:{item_id}", *(f"task:{task_id}" for task_id in ids)
        )
