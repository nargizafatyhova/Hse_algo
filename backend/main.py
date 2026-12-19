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
