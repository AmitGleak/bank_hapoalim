"""Consumer handler for PROCESS_REQUESTED.

Idempotent: Kafka delivers at-least-once, so the same event may arrive more than once.
"""

import asyncio
import logging
import uuid
from typing import Any

from sqlalchemy import func

from app.core.config import get_settings
from app.core.database import SessionFactory
from app.deposits.models import Deposit, DepositStatusHistory
from app.processing import rules
from app.processing.models import ProcessingAttempt

log = logging.getLogger(__name__)

EXPECTED_STATUS = {"PROCESS": "PENDING", "RETRY": "FAILED"}
KIND_LABELS = {"PROCESS": "עיבוד", "RETRY": "ניסיון חוזר"}


async def run_attempt(
    session_factory: SessionFactory,
    attempt_id: uuid.UUID,
    actor: str,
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
                    reason=f"{KIND_LABELS[attempt.kind]} התבקש על ידי {actor}",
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
            decision = rules.simulated_failure()
        else:
            decision = rules.decide(deposit.currency, deposit.amount)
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


async def handle_process_requested(session_factory: SessionFactory, payload: dict[str, Any]) -> str:
    settings = get_settings()
    return await run_attempt(
        session_factory,
        uuid.UUID(payload["attempt_id"]),
        payload["requested_by"],
        delay_seconds=settings.processing_delay_seconds,
        failure_ids=settings.simulated_failures,
    )
