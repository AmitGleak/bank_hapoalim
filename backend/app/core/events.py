"""Event contract for the `deposits.events` topic.

Every message is keyed by deposit_id, so all events for one deposit land on the same
partition and are consumed in publish order (import before process). Payload builders
live in the module that publishes them (imports/events.py, processing/events.py).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

DEPOSIT_IMPORTED = "DEPOSIT_IMPORTED"
PROCESS_REQUESTED = "PROCESS_REQUESTED"
SCHEMA_VERSION = 1


def make_event(event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "schema_version": SCHEMA_VERSION,
        "occurred_at": datetime.now(UTC).isoformat(),
        "payload": payload,
    }
