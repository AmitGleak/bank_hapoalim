import uuid
from typing import Any

from app.core.events import PROCESS_REQUESTED, make_event


def process_requested(
    attempt_id: uuid.UUID, deposit_id: str, batch_id: uuid.UUID, kind: str, requested_by: str
) -> dict[str, Any]:
    return make_event(
        PROCESS_REQUESTED,
        {
            "attempt_id": str(attempt_id),
            "deposit_id": deposit_id,
            "batch_id": str(batch_id),
            "kind": kind,  # PROCESS | RETRY
            "requested_by": requested_by,
        },
    )
