"""Event contract for the `deposits.events` topic.

Every message is keyed by deposit_id, so all events for one deposit land on the same
partition and are consumed in publish order (import before process).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.ingest import ValidRow

DEPOSIT_IMPORTED = "DEPOSIT_IMPORTED"
PROCESS_REQUESTED = "PROCESS_REQUESTED"
SCHEMA_VERSION = 1


def _envelope(event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "schema_version": SCHEMA_VERSION,
        "occurred_at": datetime.now(UTC).isoformat(),
        "payload": payload,
    }


def process_requested(
    attempt_id: uuid.UUID, deposit_id: str, batch_id: uuid.UUID, kind: str, requested_by: str
) -> dict[str, Any]:
    return _envelope(
        PROCESS_REQUESTED,
        {
            "attempt_id": str(attempt_id),
            "deposit_id": deposit_id,
            "batch_id": str(batch_id),
            "kind": kind,  # PROCESS | RETRY
            "requested_by": requested_by,
        },
    )


def deposit_imported(row: ValidRow, batch_id: uuid.UUID, uploaded_by: str) -> dict[str, Any]:
    return _envelope(
        DEPOSIT_IMPORTED,
        {
            "batch_id": str(batch_id),
            "row_number": row.row_number,
            "deposit_id": row.deposit_id,
            "customer_id": row.customer_id,
            "branch_id": row.branch_id,
            "currency": row.currency,
            "amount": str(row.amount),  # string keeps decimal precision on the wire
            "received_date": row.received_date.isoformat(),
            "uploaded_by": uploaded_by,
        },
    )
