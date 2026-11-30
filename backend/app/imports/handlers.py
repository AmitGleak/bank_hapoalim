"""Consumer handler for DEPOSIT_IMPORTED.

Idempotent: Kafka delivers at-least-once, so the same event may arrive more than once.
"""

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import SessionFactory
from app.deposits.models import Deposit, DepositStatusHistory
from app.imports.models import ImportRowResult

def short_id(batch_id: uuid.UUID) -> str:
    """First block of the batch UUID, as the UI shows it (full IDs garble right-to-left text)."""
    return str(batch_id).split("-")[0]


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
        f"{field} במקור {getattr(existing, field)}, בשורה זו {getattr(incoming, field)}"
        for field in COMPARED_FIELDS
        if getattr(existing, field) != getattr(incoming, field)
    ]


async def store_imported_deposit(session: AsyncSession, d: ImportedDeposit) -> str:
    """Store a newly imported deposit as PENDING, or classify it as DUPLICATE / CONFLICT.

    Returns the outcome (or "REDELIVERY" when this exact row was already handled).
    """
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
                reason=f"נקלטה מאצווה {short_id(d.batch_id)}, שורה {d.row_number}",
                actor=d.uploaded_by,
            )
        )
        await _record_row_result(session, d, "ACCEPTED", None)
        return "ACCEPTED"

    # 3. deposit_id already exists: the original record is kept either way.
    existing = await session.scalar(select(Deposit).where(Deposit.deposit_id == d.deposit_id))
    origin = f"אצווה {short_id(existing.batch_id)}, שורה {existing.source_row}"
    diffs = _differences(existing, d)
    if not diffs:
        await _record_row_result(session, d, "DUPLICATE", f"זהה להפקדה שכבר נקלטה ({origin})")
        return "DUPLICATE"
    await _record_row_result(
        session, d, "CONFLICT", f"מזהה ההפקדה כבר נקלט ({origin}) עם ערכים שונים: {'; '.join(diffs)}"
    )
    return "CONFLICT"


async def handle_deposit_imported(session_factory: SessionFactory, payload: dict[str, Any]) -> str:
    deposit = ImportedDeposit.from_payload(payload)
    async with session_factory() as session, session.begin():
        return await store_imported_deposit(session, deposit)
