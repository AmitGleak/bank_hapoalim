"""Queue processing attempts and publish PROCESS_REQUESTED events.

Idempotency of the *request* (double click, concurrent clicks): the partial unique index
`ux_attempts_one_inflight` allows at most one QUEUED/RUNNING attempt per deposit, so a
second request for a deposit that is already in flight inserts nothing.
"""

import logging
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import SessionLocal
from app.core.kafka.producer import EventPublisher
from app.deposits.models import Deposit
from app.processing.events import process_requested
from app.processing.models import ProcessingAttempt
from app.users.models import User

log = logging.getLogger(__name__)


class PublishError(RuntimeError):
    pass


@dataclass
class QueueResult:
    queued: list[str] = field(default_factory=list)  # deposit IDs with a new attempt
    already_in_flight: list[str] = field(default_factory=list)
    attempt_ids: dict[str, uuid.UUID] = field(default_factory=dict)


async def pending_in_branch(session: AsyncSession, batch_id: uuid.UUID, user: User) -> list[Deposit]:
    """The batch's PENDING deposits in the caller's branch (branch scope enforced server-side)."""
    return list(
        (
            await session.scalars(
                select(Deposit)
                .where(Deposit.batch_id == batch_id)
                .where(Deposit.branch_id == user.branch_id)
                .where(Deposit.status == "PENDING")
                .order_by(Deposit.deposit_id)
            )
        ).all()
    )


async def queue_attempts(
    session: AsyncSession,
    publisher: EventPublisher,
    user: User,
    deposits: list[Deposit],
    kind: str,
) -> QueueResult:
    """Create one attempt per deposit (skipping in-flight ones), commit, then publish."""
    result = QueueResult()
    for dep in deposits:
        attempt_id = await session.scalar(
            pg_insert(ProcessingAttempt)
            .values(
                attempt_id=uuid.uuid4(),
                deposit_id=dep.deposit_id,
                batch_id=dep.batch_id,
                requested_by=user.id,
                kind=kind,
                status="QUEUED",
            )
            .on_conflict_do_nothing()  # hits ux_attempts_one_inflight
            .returning(ProcessingAttempt.attempt_id)
        )
        if attempt_id is None:
            result.already_in_flight.append(dep.deposit_id)
        else:
            result.queued.append(dep.deposit_id)
            result.attempt_ids[dep.deposit_id] = attempt_id
    await session.commit()  # attempts must exist before the consumer sees the events

    if not result.attempt_ids:
        return result
    batch_of = {d.deposit_id: d.batch_id for d in deposits}
    try:
        await publisher.publish_many(
            [
                (dep_id, process_requested(att_id, dep_id, batch_of[dep_id], kind, user.username))
                for dep_id, att_id in result.attempt_ids.items()
            ]
        )
    except Exception as exc:
        log.exception("Publishing %d PROCESS_REQUESTED events failed", len(result.attempt_ids))
        # Close the attempts so they do not block future requests via the in-flight index.
        async with SessionLocal() as s, s.begin():
            await s.execute(
                update(ProcessingAttempt)
                .where(ProcessingAttempt.attempt_id.in_(list(result.attempt_ids.values())))
                .where(ProcessingAttempt.status == "QUEUED")
                .values(status="DONE", result="PUBLISH_FAILED")
            )
        raise PublishError(str(exc)) from exc
    return result
