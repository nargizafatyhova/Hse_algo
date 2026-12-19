import asyncio
from random import uniform

from models.ads import Ad
from repositories.ads import Items, PolicyRepository
from repositories.predictions import Predictions
from repositories.tasks import MissingRecord, Tasks

rules = PolicyRepository()


async def predict(ad: Ad, rules: PolicyRepository = rules) -> bool:
    """True означает нарушение."""
    await asyncio.sleep(uniform(0.1, 6.0))
    return ad.images_qty < rules.minimum_images(ad.is_verified_seller)


async def load_ad(acquire, item_id: int):
    async with acquire() as conn:
        ad = await Items(conn).get(item_id)
    if ad is None:
        raise MissingRecord("Item not found")
    return ad


async def simple_predict(acquire, item_id: int) -> bool:
    return await predict(await load_ad(acquire, item_id))


async def submit(acquire, item_id: int):
    async with acquire() as conn:
        event = await Tasks(conn).enqueue(item_id)
    return {"task_id": event.task_id, "status": "pending"}


async def cached_prediction(acquire, cache, item_id: int):
    return await Predictions(acquire, cache).for_item(item_id, simple_predict)


async def status(acquire, cache, task_id: int):
    return await Predictions(acquire, cache).for_task(task_id)


async def close(acquire, cache, item_id: int):
    await Predictions(acquire, cache).close(item_id)
    return {"item_id": item_id, "is_closed": True}
