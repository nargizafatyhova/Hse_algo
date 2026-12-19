import logging

import settings
from repositories.ads import Items
from repositories.predictions import Predictions
from repositories.tasks import MissingRecord, Tasks
from services.model import Model

logger = logging.getLogger(__name__)

predict = Model(settings.MODEL_MAX_CONCURRENCY).predict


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
    logger.info("Enqueued task %s, event %s", event.task_id, event.event_id)
    return {"task_id": event.task_id, "status": "pending"}


async def cached_prediction(acquire, cache, item_id: int):
    return await Predictions(acquire, cache).for_item(item_id, simple_predict)


async def status(acquire, cache, task_id: int):
    return await Predictions(acquire, cache).for_task(task_id)


async def close(acquire, cache, item_id: int):
    await Predictions(acquire, cache).close(item_id)
    return {"item_id": item_id, "is_closed": True}
