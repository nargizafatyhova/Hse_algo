import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from clients.cache import cache_client
from clients.postgres import database_pool
from repositories.tasks import MissingRecord
from routes.moderation import router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    async with database_pool() as acquire, cache_client() as cache:
        app.state.cache = cache
        app.state.database = acquire
        yield


app = FastAPI(lifespan=lifespan)
app.include_router(router)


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
    logger.exception("Moderation failed")
    return JSONResponse(status_code=500, content={"detail": "Internal error"})


@app.get("/")
async def root():
    return {"message": "Hello World"}
