import json
import logging
from datetime import UTC, datetime

import settings

AUDIT_LOG = settings.LOGS / "predictions.jsonl"

logger = logging.getLogger(__name__)


def append(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(
            json.dumps(
                {"time": datetime.now(UTC).isoformat(), **payload},
                ensure_ascii=False,
            )
            + "\n"
        )


def record(item_id: int, result: bool, route: str):
    try:
        append(AUDIT_LOG, {"item_id": item_id, "result": result, "route": route})
    except OSError as exc:
        logger.warning("Audit log unavailable: %s", exc)
