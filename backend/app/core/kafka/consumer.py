"""Kafka consumer loop for `deposits.events`.

Delivery semantics: at-least-once. For every message the handler commits its DB work
first and the Kafka offset is committed second, so a crash between the two re-delivers
the message; handlers are idempotent, so re-delivery has no business effect.

The consumer knows nothing about business logic: main.py passes a map of
event_type -> handler, and each handler lives in its own module.
"""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from aiokafka import AIOKafkaConsumer, ConsumerRecord, TopicPartition

from app.core.config import Settings
from app.core.database import SessionFactory, SessionLocal

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 5

# A handler gets a session factory (it owns its transactions) and the event payload,
# and returns a short outcome string for logging.
EventHandler = Callable[[SessionFactory, dict[str, Any]], Awaitable[str]]


async def dispatch(handlers: Mapping[str, EventHandler], session_factory: SessionFactory, event: dict[str, Any]) -> str:
    event_type = event.get("event_type")
    handler = handlers.get(event_type)  # type: ignore[arg-type]
    if handler is None:
        log.warning("Unknown event type %r; skipping event %s", event_type, event.get("event_id"))
        return "IGNORED"
    return await handler(session_factory, event["payload"])


class DepositConsumer:
    def __init__(self, settings: Settings, handlers: Mapping[str, EventHandler]) -> None:
        self._handlers = handlers
        self._consumer = AIOKafkaConsumer(
            settings.kafka_topic,
            bootstrap_servers=settings.kafka_bootstrap,
            group_id=settings.kafka_consumer_group,
            enable_auto_commit=False,
            auto_offset_reset="earliest",
        )
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        await self._consumer.start()
        self._task = asyncio.create_task(self._run(), name="deposit-consumer")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        await self._consumer.stop()

    async def _run(self) -> None:
        log.info("Consumer started")
        async for msg in self._consumer:
            await self._handle(msg)
            await self._consumer.commit({TopicPartition(msg.topic, msg.partition): msg.offset + 1})

    async def _handle(self, msg: ConsumerRecord) -> None:
        where = f"{msg.topic}[{msg.partition}]@{msg.offset} key={msg.key!r}"
        try:
            event = json.loads(msg.value)
        except (TypeError, ValueError):
            log.error("Skipping undecodable message %s", where)
            return

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                outcome = await dispatch(self._handlers, SessionLocal, event)
                log.info("%s %s -> %s", where, event.get("event_type"), outcome)
                return
            except (KeyError, ValueError, TypeError):
                # Malformed payload: retrying cannot help.
                log.exception("Skipping malformed event %s", where)
                return
            except Exception:
                log.exception("Handling %s failed (attempt %d/%d)", where, attempt, MAX_ATTEMPTS)
                if attempt < MAX_ATTEMPTS:
                    await asyncio.sleep(min(2**attempt, 10))
        # Give up so one poison message does not block the partition forever.
        # A production system would route it to a dead-letter topic instead.
        log.error("Giving up on %s after %d attempts", where, MAX_ATTEMPTS)
