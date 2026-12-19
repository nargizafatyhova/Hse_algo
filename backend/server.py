"""Run the API with JSON logging from the first Uvicorn message."""

import os

import uvicorn

from main import app
from observability.tracing import configure

if __name__ == "__main__":
    configure("api")
    uvicorn.run(
        app,
        host=os.getenv("API_HOST", "127.0.0.1"),
        port=int(os.getenv("API_PORT", "8000")),
        log_config=None,
        access_log=False,
    )
