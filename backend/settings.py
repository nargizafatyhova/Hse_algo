import os
from pathlib import Path

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5435/hw"
)
KAFKA_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
TOPIC = "moderation.requests"
DLQ = TOPIC + ".dlq"
LOGS = Path(os.getenv("LOG_DIR", "logs"))
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")

MODEL_DELAY_MIN_S = float(os.getenv("MODEL_DELAY_MIN_S", "0.1"))
MODEL_DELAY_MAX_S = float(os.getenv("MODEL_DELAY_MAX_S", "6"))
MODEL_FAILURE_RATE = float(os.getenv("MODEL_FAILURE_RATE", "0"))
MODEL_TIMEOUT_S = float(os.getenv("MODEL_TIMEOUT_S", "3"))
MODEL_MAX_CONCURRENCY = int(os.getenv("MODEL_MAX_CONCURRENCY", "16"))
MODEL_QUEUE_TIMEOUT_S = float(os.getenv("MODEL_QUEUE_TIMEOUT_S", "0.05"))
DATABASE_POOL_SIZE = int(os.getenv("DATABASE_POOL_SIZE", "10"))
DATABASE_ACQUIRE_TIMEOUT_S = float(os.getenv("DATABASE_ACQUIRE_TIMEOUT_S", "0.5"))
WORKER_METRICS_PORT = int(os.getenv("WORKER_METRICS_PORT", "8001"))
RELAY_METRICS_PORT = int(os.getenv("RELAY_METRICS_PORT", "8002"))
METRICS_HOST = os.getenv("METRICS_HOST", "0.0.0.0")

if not (
    0 <= MODEL_DELAY_MIN_S <= MODEL_DELAY_MAX_S
    and 0 <= MODEL_FAILURE_RATE <= 1
    and MODEL_TIMEOUT_S > 0
    and MODEL_MAX_CONCURRENCY >= 0
    and MODEL_QUEUE_TIMEOUT_S > 0
    and DATABASE_POOL_SIZE > 0
    and DATABASE_ACQUIRE_TIMEOUT_S > 0
):
    raise ValueError("Invalid model or pool settings")
