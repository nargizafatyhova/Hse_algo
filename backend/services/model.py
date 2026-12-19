import asyncio
from random import random, uniform
from time import perf_counter

import settings
from models.ads import Ad
from observability import metrics
from repositories.ads import PolicyRepository


class ModelError(Exception):
    pass


class ModelTimeout(ModelError):
    pass


class ModelBusy(ModelError):
    pass


class Model:
    def __init__(self, limit: int):
        # Zero explicitly disables admission control for the comparison run.
        self.slots = asyncio.Semaphore(limit) if limit else None
        self.rules = PolicyRepository()

    async def _infer(self, ad: Ad) -> bool:
        await asyncio.sleep(
            uniform(settings.MODEL_DELAY_MIN_S, settings.MODEL_DELAY_MAX_S)
        )
        if random() < settings.MODEL_FAILURE_RATE:
            raise ModelError("Injected failure")
        return ad.images_qty < self.rules.minimum_images(ad.is_verified_seller)

    async def predict(self, ad: Ad) -> bool:
        if self.slots is not None:
            try:
                async with asyncio.timeout(settings.MODEL_QUEUE_TIMEOUT_S):
                    await self.slots.acquire()
            except TimeoutError as exc:
                metrics.rejected.inc()
                raise ModelBusy("Model capacity exhausted") from exc
        start = perf_counter()
        metrics.model_active.inc()
        try:
            async with asyncio.timeout(settings.MODEL_TIMEOUT_S):
                result = await self._infer(ad)
            metrics.predictions.labels("violation" if result else "ok").inc()
            return result
        except TimeoutError as exc:
            metrics.predictions.labels("timeout").inc()
            raise ModelTimeout("Model timed out") from exc
        except Exception:
            metrics.predictions.labels("error").inc()
            raise
        finally:
            metrics.model_time.observe(perf_counter() - start)
            metrics.model_active.dec()
            if self.slots is not None:
                self.slots.release()
