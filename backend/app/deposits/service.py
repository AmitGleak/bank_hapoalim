"""Branch-scoped deposit queries.

Every deposits read goes through `scoped()` / `get_scoped_deposit()`: the branch always
comes from the authenticated user, never from the request.
"""

import uuid

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deposits.models import Deposit, DepositStatusHistory
from app.deposits.schemas import STATUSES, AttemptOut, DepositDetail, DepositList, DepositOut, HistoryOut
from app.processing.models import ProcessingAttempt
from app.users.models import User


def scoped(stmt: Select, user: User) -> Select:
    """Restrict a deposits query to the user's branch. Branch-less users (ops) see all."""
    return stmt if user.branch_id is None else stmt.where(Deposit.branch_id == user.branch_id)


async def get_scoped_deposit(session: AsyncSession, deposit_id: str, user: User) -> Deposit | None:
    """The deposit if it exists and the user may see it, else None (callers answer 404, so IDs do not leak)."""
    deposit = await session.get(Deposit, deposit_id)
    if deposit is None or (user.branch_id is not None and deposit.branch_id != user.branch_id):
        return None
    return deposit


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def list_deposits(
    session: AsyncSession,
    user: User,
    *,
    status: str | None,
    q: str | None,
    batch_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> DepositList:
    stmt = scoped(select(Deposit), user)
    if status:
        stmt = stmt.where(Deposit.status == status)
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


async def get_deposit_detail(session: AsyncSession, deposit: Deposit, user: User) -> DepositDetail:
    rows = (
        await session.execute(
            select(ProcessingAttempt, User.username)
            .join(User, User.id == ProcessingAttempt.requested_by)
            .where(ProcessingAttempt.deposit_id == deposit.deposit_id)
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


async def get_history(session: AsyncSession, deposit_id: str) -> list[HistoryOut]:
    history = (
        await session.scalars(
            select(DepositStatusHistory)
            .where(DepositStatusHistory.deposit_id == deposit_id)
            .order_by(DepositStatusHistory.at, DepositStatusHistory.id)
        )
    ).all()
    return [HistoryOut.model_validate(h, from_attributes=True) for h in history]
