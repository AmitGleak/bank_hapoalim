import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Outcome = Literal["ACCEPTED", "DUPLICATE", "CONFLICT", "INVALID"]
OUTCOMES: tuple[str, ...] = Outcome.__args__  # type: ignore[attr-defined]


class ImportAccepted(BaseModel):
    batch_id: uuid.UUID
    total_rows: int
    published: int
    invalid: int


class ImportBatchItem(BaseModel):
    """One line of the batch list."""

    batch_id: uuid.UUID
    filename: str
    uploaded_by: str
    created_at: datetime
    total_rows: int
    invalid: int


class RowResultOut(BaseModel):
    row_number: int
    deposit_id: str | None
    outcome: Outcome
    reason: str | None


class ImportSummary(BaseModel):
    batch_id: uuid.UUID
    filename: str
    uploaded_by: str
    total_rows: int
    accepted: int
    duplicates: int
    conflicts: int
    invalid: int
    pending: int  # published rows the consumer has not handled yet
    complete: bool
    rows: list[RowResultOut]
