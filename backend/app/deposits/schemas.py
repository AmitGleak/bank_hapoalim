import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

Status = Literal["PENDING", "PROCESSING", "COMPLETED", "REVIEW_REQUIRED", "FAILED"]
STATUSES: tuple[str, ...] = Status.__args__  # type: ignore[attr-defined]


class DepositOut(BaseModel):
    deposit_id: str
    customer_id: str
    branch_id: str
    currency: str
    amount: Decimal
    received_date: date
    status: Status
    decision_reason: str | None
    policy_ref: str | None
    batch_id: uuid.UUID
    source_row: int
    created_at: datetime
    updated_at: datetime


class DepositList(BaseModel):
    scope: str  # branch the results are limited to, or "ALL"
    total: int  # matching the filters
    counts_by_status: dict[str, int]  # whole scope, ignoring filters (the branch summary)
    items: list[DepositOut]


class AttemptOut(BaseModel):
    attempt_id: uuid.UUID
    kind: str
    status: str
    result: str | None
    requested_by: str
    requested_at: datetime
    finished_at: datetime | None


class DepositDetail(DepositOut):
    can_retry: bool
    attempts: list[AttemptOut]


class HistoryOut(BaseModel):
    from_status: str | None
    to_status: str
    reason: str | None
    actor: str
    attempt_id: uuid.UUID | None
    at: datetime
