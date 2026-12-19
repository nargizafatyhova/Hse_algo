from models.ads import Ad
from repositories.ads import Items, PolicyRepository
from repositories.tasks import MissingRecord, Tasks

rules = PolicyRepository()


def predict(ad: Ad, rules: PolicyRepository = rules) -> bool:
    """True означает нарушение."""
    return ad.images_qty < rules.minimum_images(ad.is_verified_seller)


async def load_ad(acquire, item_id: int):
    async with acquire() as conn:
        ad = await Items(conn).get(item_id)
    if ad is None:
        raise MissingRecord("Item not found")
    return ad


async def simple_predict(acquire, item_id: int) -> bool:
    return predict(await load_ad(acquire, item_id))


async def submit(acquire, item_id: int):
    async with acquire() as conn:
        event = await Tasks(conn).enqueue(item_id)
    return {"task_id": event.task_id, "status": "pending"}


async def status(acquire, task_id: int):
    async with acquire() as conn:
        return await Tasks(conn).get(task_id)
