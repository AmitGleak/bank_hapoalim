import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import Select, func, select

from app.auth import CurrentUser, SessionDep, require_roles
from app.models import Deposit, DepositStatusHistory, ProcessingAttempt, User
from app.process_service import PublishError, queue_attempts

router = APIRouter(prefix="/deposits", tags=["deposits"])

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


class RetryQueued(BaseModel):
    deposit_id: str
    attempt_id: uuid.UUID


def scoped(stmt: Select, user: User) -> Select:
    """Restrict a deposits query to the user's branch. Branch-less users (ops) see all."""
    return stmt if user.branch_id is None else stmt.where(Deposit.branch_id == user.branch_id)


async def get_scoped_deposit(session: SessionDep, deposit_id: str, user: User) -> Deposit:
    """Load a deposit the user may see. Other branches get 404, not 403, so IDs do not leak."""
    deposit = await session.get(Deposit, deposit_id)
    if deposit is None or (user.branch_id is not None and deposit.branch_id != user.branch_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deposit not found")
    return deposit


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get("", response_model=DepositList)
async def list_deposits(
    session: SessionDep,
    user: CurrentUser,
    status_: Annotated[Status | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=64, description="Deposit ID search (substring)")] = None,
    batch_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DepositList:
    stmt = scoped(select(Deposit), user)
    if status_:
        stmt = stmt.where(Deposit.status == status_)
    if q and q.strip():
        stmt = stmt.where(Deposit.deposit_id.ilike(f"%{_escape_like(q.strip())}%", escape="\\"))
    if batch_id:
        stmt = stmt.where(Deposit.batch_id == batch_id)

    total = await session.scalar(select(func.count()).select_from(stmt.subquery()))
    items = (await session.scalars(stmt.order_by(Deposit.deposit_id).limit(limit).offset(offset))).all()
    counts = dict(
        (await session.execute(scoped(select(Deposit.status, func.count()), user).group_by(Deposit.status))).all()
    )
    return DepositList(
        scope=user.branch_id or "ALL",
        total=total or 0,
        counts_by_status={s: counts.get(s, 0) for s in STATUSES},
        items=[DepositOut.model_validate(d, from_attributes=True) for d in items],
    )


@router.get("/{deposit_id}", response_model=DepositDetail)
async def get_deposit(deposit_id: str, session: SessionDep, user: CurrentUser) -> DepositDetail:
    deposit = await get_scoped_deposit(session, deposit_id, user)
    rows = (
        await session.execute(
            select(ProcessingAttempt, User.username)
            .join(User, User.id == ProcessingAttempt.requested_by)
            .where(ProcessingAttempt.deposit_id == deposit_id)
            .order_by(ProcessingAttempt.requested_at)
        )
    ).all()
    attempts = [
        AttemptOut(
            attempt_id=a.attempt_id,
            kind=a.kind,
            status=a.status,
            result=a.result,
            requested_by=username,
            requested_at=a.requested_at,
            finished_at=a.finished_at,
        )
        for a, username in rows
    ]
    in_flight = any(a.status in ("QUEUED", "RUNNING") for a in attempts)
    return DepositDetail(
        **DepositOut.model_validate(deposit, from_attributes=True).model_dump(),
        can_retry=deposit.status == "FAILED" and not in_flight and user.role in ("banker", "manager"),
        attempts=attempts,
    )


@router.get("/{deposit_id}/history", response_model=list[HistoryOut])
async def get_history(deposit_id: str, session: SessionDep, user: CurrentUser) -> list[HistoryOut]:
    await get_scoped_deposit(session, deposit_id, user)
    history = (
        await session.scalars(
            select(DepositStatusHistory)
            .where(DepositStatusHistory.deposit_id == deposit_id)
            .order_by(DepositStatusHistory.at, DepositStatusHistory.id)
        )
    ).all()
    return [HistoryOut.model_validate(h, from_attributes=True) for h in history]


@router.post("/{deposit_id}/retry", status_code=status.HTTP_202_ACCEPTED, response_model=RetryQueued)
async def retry_deposit(
    deposit_id: str,
    request: Request,
    session: SessionDep,
    user: User = require_roles("banker", "manager"),
) -> RetryQueued:
    """Explicit banker action: retry a FAILED deposit in the caller's branch."""
    deposit = await get_scoped_deposit(session, deposit_id, user)
    if deposit.status != "FAILED":
        raise HTTPException(status.HTTP_409_CONFLICT, f"Only FAILED deposits can be retried (status is {deposit.status})")
    try:
        result = await queue_attempts(session, request.app.state.publisher, user, [deposit], "RETRY")
    except PublishError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Could not queue retry: {exc}") from exc
    if not result.queued:
        raise HTTPException(status.HTTP_409_CONFLICT, "A processing attempt for this deposit is already in flight")
    return RetryQueued(deposit_id=deposit_id, attempt_id=result.attempt_ids[deposit_id])
