import os
from pathlib import Path

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5435/hw"
)
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
TOPIC = "moderation.requests"
DLQ = TOPIC + ".dlq"
LOGS = Path(os.getenv("LOG_DIR", "logs"))
