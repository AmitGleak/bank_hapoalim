"""ORM models mirroring db/init/001_schema.sql (the SQL file is the source of truth)."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True)
    role: Mapped[str]
    branch_id: Mapped[str | None]


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str]
    total_rows: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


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


class ImportRowResult(Base):
    __tablename__ = "import_row_results"

    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("import_batches.id"), primary_key=True)
    row_number: Mapped[int] = mapped_column(primary_key=True)
    deposit_id: Mapped[str | None]
    outcome: Mapped[str]  # ACCEPTED | DUPLICATE | CONFLICT | INVALID
    reason: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ProcessingAttempt(Base):
    __tablename__ = "processing_attempts"

    attempt_id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    deposit_id: Mapped[str] = mapped_column(ForeignKey("deposits.deposit_id"))
    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("import_batches.id"))
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str]  # PROCESS | RETRY
    status: Mapped[str] = mapped_column(default="QUEUED")  # QUEUED | RUNNING | DONE
    result: Mapped[str | None]
    requested_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None]


class DepositStatusHistory(Base):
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
