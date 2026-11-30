import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Deposit(Base):
    __tablename__ = "deposits"

    deposit_id: Mapped[str] = mapped_column(primary_key=True)
    customer_id: Mapped[str]
    branch_id: Mapped[str]
    currency: Mapped[str]
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    received_date: Mapped[date]
    status: Mapped[str] = mapped_column(default="PENDING")
    decision_reason: Mapped[str | None]
    policy_ref: Mapped[str | None]
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("import_batches.id"))
    source_row: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class DepositStatusHistory(Base):
    """Audit trail: one row per status transition."""

    __tablename__ = "deposit_status_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    deposit_id: Mapped[str] = mapped_column(ForeignKey("deposits.deposit_id"))
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("import_batches.id"))
    attempt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("processing_attempts.attempt_id"))
    from_status: Mapped[str | None]
    to_status: Mapped[str]
    reason: Mapped[str | None]
    actor: Mapped[str]
    at: Mapped[datetime] = mapped_column(server_default=func.now())
