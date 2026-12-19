import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime
from uuid import uuid4

trace_id = ContextVar("trace_id", default="-")


def request_id(value: str | None):
    # Only a short printable ASCII tag goes back to HTTP and into log files.
    if (
        value
        and len(value) <= 128
        and value.isascii()
        and value.isprintable()
        and value.strip()
    ):
        return value
    return uuid4().hex


class JsonFormatter(logging.Formatter):
    def __init__(self, process):
        super().__init__()
        self.process = process

    def format(self, record):
        data = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "process": self.process,
            "level": record.levelname,
            "trace_id": trace_id.get(),
            "message": record.getMessage(),
        }
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        return json.dumps(data, ensure_ascii=False)


def configure(process):
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter(process))
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error"):
        log = logging.getLogger(name)
        log.handlers.clear()
        log.propagate = name != "uvicorn.access"
    logging.getLogger("aiokafka").setLevel(logging.WARNING)
