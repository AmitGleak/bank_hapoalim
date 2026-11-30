import asyncio
import json
from typing import Any

from aiokafka import AIOKafkaProducer

from app.core.config import Settings


class EventPublisher:
    """Thin wrapper around AIOKafkaProducer: JSON values, deposit_id keys."""

    def __init__(self, settings: Settings) -> None:
        self._topic = settings.kafka_topic
        self._producer = AIOKafkaProducer(
            bootstrap_servers=settings.kafka_bootstrap,
            acks="all",
            enable_idempotence=True,  # no broker-side duplicates on producer retries
            key_serializer=lambda k: k.encode("utf-8"),
            value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
        )

    async def start(self) -> None:
        await self._producer.start()

    async def stop(self) -> None:
        await self._producer.stop()

    async def publish_many(self, events: list[tuple[str, dict[str, Any]]]) -> None:
        """Publish (key, event) pairs and wait until the broker acknowledges all of them.

        Messages are enqueued in order first, so per-key ordering is preserved.
        """
        futures = [await self._producer.send(self._topic, key=key, value=event) for key, event in events]
        await asyncio.gather(*futures)
