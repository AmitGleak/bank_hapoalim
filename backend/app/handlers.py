"""Business handlers for consumed events.

Handlers must be idempotent: Kafka delivers at-least-once, so the same event may arrive
more than once. Imports run in one transaction; processing runs in two (see below).
"""

import asyncio
import logging
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import events, processing
from app.config import get_settings
from app.models import Deposit, DepositStatusHistory, ImportRowResult, ProcessingAttempt

log = logging.getLogger(__name__)

# Fields that define "the same deposit" when the same deposit_id appears again.
COMPARED_FIELDS = ("customer_id", "branch_id", "currency", "amount", "received_date")


@dataclass(frozen=True)
class ImportedDeposit:
    batch_id: uuid.UUID
    row_number: int
    deposit_id: str
    customer_id: str
    branch_id: str
    currency: str
    amount: Decimal
    received_date: date
    uploaded_by: str

    @classmethod
    def from_payload(cls, p: dict[str, Any]) -> "ImportedDeposit":
        return cls(
            batch_id=uuid.UUID(p["batch_id"]),
            row_number=int(p["row_number"]),
            deposit_id=p["deposit_id"],
            customer_id=p["customer_id"],
            branch_id=p["branch_id"],
            currency=p["currency"],
            amount=Decimal(p["amount"]),
            received_date=date.fromisoformat(p["received_date"]),
            uploaded_by=p["uploaded_by"],
        )


async def _record_row_result(session: AsyncSession, d: ImportedDeposit, outcome: str, reason: str | None) -> None:
    await session.execute(
        pg_insert(ImportRowResult)
        .values(batch_id=d.batch_id, row_number=d.row_number, deposit_id=d.deposit_id, outcome=outcome, reason=reason)
        .on_conflict_do_nothing(index_elements=["batch_id", "row_number"])
    )


def _differences(existing: Deposit, incoming: ImportedDeposit) -> list[str]:
    return [
        f"{field}: {getattr(existing, field)} -> {getattr(incoming, field)}"
        for field in COMPARED_FIELDS
        if getattr(existing, field) != getattr(incoming, field)
    ]


async def handle_deposit_imported(session: AsyncSession, payload: dict[str, Any]) -> str:
    """Store a newly imported deposit as PENDING, or classify it as DUPLICATE / CONFLICT.

    Returns the outcome (or "REDELIVERY" when this exact row was already handled).
    """
    d = ImportedDeposit.from_payload(payload)

    # 1. Redelivery guard: this (batch, row) already has a result -> nothing to do.
    if await session.get(ImportRowResult, (d.batch_id, d.row_number)) is not None:
        return "REDELIVERY"

    # 2. First valid row wins: insert only if the deposit_id is new across all batches.
    inserted = await session.scalar(
        pg_insert(Deposit)
        .values(
            deposit_id=d.deposit_id,
            customer_id=d.customer_id,
            branch_id=d.branch_id,
            currency=d.currency,
            amount=d.amount,
            received_date=d.received_date,
            status="PENDING",
            batch_id=d.batch_id,
            source_row=d.row_number,
        )
        .on_conflict_do_nothing(index_elements=["deposit_id"])
        .returning(Deposit.deposit_id)
    )

    if inserted is not None:
        session.add(
            DepositStatusHistory(
                deposit_id=d.deposit_id,
                batch_id=d.batch_id,
                from_status=None,
                to_status="PENDING",
                reason=f"Imported from batch {d.batch_id} row {d.row_number}",
                actor=d.uploaded_by,
            )
        )
        await _record_row_result(session, d, "ACCEPTED", None)
        return "ACCEPTED"

    # 3. deposit_id already exists: the original record is kept either way.
    existing = await session.scalar(select(Deposit).where(Deposit.deposit_id == d.deposit_id))
    origin = f"batch {existing.batch_id} row {existing.source_row}"
    diffs = _differences(existing, d)
    if not diffs:
        await _record_row_result(session, d, "DUPLICATE", f"Identical to deposit already imported ({origin})")
        return "DUPLICATE"
    await _record_row_result(
        session, d, "CONFLICT", f"deposit_id already imported ({origin}) with different values: {'; '.join(diffs)}"
    )
    return "CONFLICT"


EXPECTED_STATUS = {"PROCESS": "PENDING", "RETRY": "FAILED"}


async def handle_process_requested(
    session_factory: async_sessionmaker[AsyncSession],
    payload: dict[str, Any],
    *,
    delay_seconds: float,
    failure_ids: set[str],
) -> str:
    """Run one processing attempt: PENDING/FAILED -> PROCESSING -> final status.

    Two transactions so PROCESSING is visible while the (simulated) work runs. The
    attempt row is the idempotency record:
      QUEUED  -> start (phase 1), RUNNING -> resume after a crash (phase 2 only),
      DONE    -> redelivered event, no business effect.
    """
    attempt_id = uuid.UUID(payload["attempt_id"])
    actor = payload["requested_by"]

    # Phase 1: claim the attempt and move the deposit to PROCESSING.
    async with session_factory() as s, s.begin():
        attempt = await s.get(ProcessingAttempt, attempt_id, with_for_update=True)
        if attempt is None:
            log.error("PROCESS_REQUESTED for unknown attempt %s", attempt_id)
            return "UNKNOWN_ATTEMPT"
        if attempt.status == "DONE":
            return "REDELIVERY"
        deposit = await s.get(Deposit, attempt.deposit_id, with_for_update=True)
        if attempt.status == "QUEUED":
            expected = EXPECTED_STATUS[attempt.kind]
            if deposit.status != expected:
                attempt.status, attempt.finished_at = "DONE", func.now()
                attempt.result = f"SKIPPED: deposit was {deposit.status}, expected {expected}"
                return "SKIPPED"
            s.add(
                DepositStatusHistory(
                    deposit_id=deposit.deposit_id,
                    batch_id=deposit.batch_id,
                    attempt_id=attempt_id,
                    from_status=deposit.status,
                    to_status="PROCESSING",
                    reason=f"{attempt.kind.title()} requested by {actor}",
                    actor=actor,
                )
            )
            deposit.status = "PROCESSING"
            attempt.status = "RUNNING"
        # attempt.status == "RUNNING": a previous delivery crashed after phase 1 -> resume

    await asyncio.sleep(delay_seconds)  # simulated work

    # Phase 2: decide and finish.
    async with session_factory() as s, s.begin():
        attempt = await s.get(ProcessingAttempt, attempt_id, with_for_update=True)
        if attempt.status != "RUNNING":
            return "REDELIVERY"
        deposit = await s.get(Deposit, attempt.deposit_id, with_for_update=True)
        if attempt.kind == "PROCESS" and deposit.deposit_id in failure_ids:
            decision = processing.simulated_failure()
        else:
            decision = processing.decide(deposit.currency, deposit.amount)
        s.add(
            DepositStatusHistory(
                deposit_id=deposit.deposit_id,
                batch_id=deposit.batch_id,
                attempt_id=attempt_id,
                from_status="PROCESSING",
                to_status=decision.status,
                reason=decision.reason,
                actor=actor,
            )
        )
        deposit.status = decision.status
        deposit.decision_reason = decision.reason
        deposit.policy_ref = decision.policy_ref
        attempt.status, attempt.result, attempt.finished_at = "DONE", decision.status, func.now()
        return decision.status


async def handle_event(session_factory: async_sessionmaker[AsyncSession], event: dict[str, Any]) -> str:
    event_type = event.get("event_type")
    if event_type == events.DEPOSIT_IMPORTED:
        async with session_factory() as s, s.begin():
            return await handle_deposit_imported(s, event["payload"])
    if event_type == events.PROCESS_REQUESTED:
        settings = get_settings()
        return await handle_process_requested(
            session_factory,
            event["payload"],
            delay_seconds=settings.processing_delay_seconds,
            failure_ids=settings.simulated_failures,
        )
    log.warning("Unknown event type %r; skipping event %s", event_type, event.get("event_id"))
    return "IGNORED"
