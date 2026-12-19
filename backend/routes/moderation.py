from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Request

from clients.cache import PredictionCache
from models.ads import Ad, Lookup
from services import audit, moderation

router = APIRouter()


async def database(request: Request):
    return request.app.state.database


async def cache_store(request: Request):
    return request.app.state.cache


Cache = Annotated[PredictionCache, Depends(cache_store)]
ConnectionFactory = Annotated[Callable, Depends(database)]


@router.post("/predict")
async def predict(ad: Ad, background: BackgroundTasks) -> bool:
    result = await moderation.predict(ad)
    background.add_task(audit.record, ad.item_id, result, "/predict")
    return result


@router.post("/simple_predict")
async def simple_predict(
    data: Lookup, background: BackgroundTasks, acquire: ConnectionFactory, cache: Cache
) -> bool:
    result = await moderation.cached_prediction(acquire, cache, data.item_id)
    background.add_task(audit.record, data.item_id, result, "/simple_predict")
    return result


@router.post("/async_predict")
async def async_predict(data: Lookup, acquire: ConnectionFactory):
    return await moderation.submit(acquire, data.item_id)


@router.get("/moderation_result/{task_id}")
async def moderation_result(
    task_id: Annotated[int, Path(gt=0, lt=2**63)],
    acquire: ConnectionFactory,
    cache: Cache,
):
    return await moderation.status(acquire, cache, task_id)


@router.post("/close")
async def close(data: Lookup, acquire: ConnectionFactory, cache: Cache):
    return await moderation.close(acquire, cache, data.item_id)
