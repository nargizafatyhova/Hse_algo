import asyncio
import signal
from contextlib import asynccontextmanager

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

import settings


@asynccontextmanager
async def publisher():
    producer = AIOKafkaProducer(
        bootstrap_servers=settings.KAFKA_SERVERS,
        enable_idempotence=True,
        request_timeout_ms=5000,
    )
    try:
        await producer.start()
        yield producer
    finally:
        await producer.stop()


@asynccontextmanager
async def subscriber():
    consumer = AIOKafkaConsumer(
        settings.TOPIC,
        bootstrap_servers=settings.KAFKA_SERVERS,
        group_id="moderation-worker",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
    )
    try:
        await consumer.start()
        yield consumer
    finally:
        await consumer.stop()


def exit_event():
    stop = asyncio.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(signum, stop.set)
    return stop


async def pause(stop, delay):
    try:
        await asyncio.wait_for(stop.wait(), timeout=delay)
    except TimeoutError:
        pass
