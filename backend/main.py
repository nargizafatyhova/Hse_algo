import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

import service
from repository import Ad, PolicyRepository

app = FastAPI()
rules = PolicyRepository()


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
    logging.exception("Moderation failed")
    return JSONResponse(status_code=500, content={"detail": "Internal error"})


@app.get("/")
async def root():
    return {"message": "Hello World"}


@app.post("/predict")
async def predict(ad: Ad) -> bool:
    return service.predict(ad, rules)


import os

import asyncpg
from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from repository import Items


class Lookup(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    item_id: int = Field(gt=0, lt=2**63)


async def connection():
    conn = await asyncpg.connect(
        os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5435/hw")
    )
    try:
        yield conn
    finally:
        await conn.close()


@app.post("/simple_predict")
async def simple_predict(data: Lookup, conn=Depends(connection)) -> bool:
    ad = await Items(conn).get(data.item_id)
    if ad is None:
        raise HTTPException(404, "Item not found")
    return service.predict(ad, rules)
