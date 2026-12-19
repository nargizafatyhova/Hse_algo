import logging
from contextlib import asynccontextmanager

import asyncpg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from clients.cache import cache_client
from clients.postgres import DatabaseBusy, database_pool
from observability.http_metrics import HttpMetrics
from observability.tracing import configure, trace_id
from repositories.tasks import MissingRecord
from routes.health import router as health_router
from routes.moderation import router
from services.model import ModelBusy, ModelError

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    configure("api")
    async with database_pool() as acquire, cache_client() as cache:
        app.state.cache = cache
        app.state.database = acquire
        yield


app = FastAPI(lifespan=lifespan)
app.include_router(router)
app.include_router(health_router)
app.add_middleware(HttpMetrics)


@app.exception_handler(ModelError)
async def model_unavailable(request: Request, exc: ModelError):
    detail = "Model is busy" if isinstance(exc, ModelBusy) else "Model is unavailable"
    return JSONResponse(
        status_code=503,
        content={"detail": detail + ". Try /async_predict."},
        headers={"Retry-After": "1"},
    )


@app.exception_handler(DatabaseBusy)
@app.exception_handler(asyncpg.PostgresConnectionError)
@app.exception_handler(TimeoutError)
async def postgres_unavailable(request: Request, exc: Exception):
    return JSONResponse(status_code=503, content={"detail": "Database is unavailable"})


@app.exception_handler(MissingRecord)
async def not_found(request: Request, exc: MissingRecord):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={
            "detail": [{"field": e["loc"], "reason": e["msg"]} for e in exc.errors()]
        },
    )


@app.exception_handler(Exception)
async def failed(request: Request, exc: Exception):
    token = trace_id.set(getattr(request.state, "trace_id", "-"))
    try:
        logger.exception("Moderation failed")
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal error"},
            headers={"X-Request-ID": trace_id.get()},
        )
    finally:
        trace_id.reset(token)


@app.get("/")
async def root():
    return {"message": "Hello World"}


@app.get("/demo", include_in_schema=False)
async def demo():
    from pathlib import Path

    from fastapi.responses import FileResponse

    return FileResponse(Path(__file__).resolve().parent / "docs" / "demo.html")
