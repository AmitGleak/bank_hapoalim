import uuid
from typing import Any

from app.core.events import DEPOSIT_IMPORTED, make_event
from app.imports.parser import ValidRow


def deposit_imported(row: ValidRow, batch_id: uuid.UUID, uploaded_by: str) -> dict[str, Any]:
    return make_event(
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
