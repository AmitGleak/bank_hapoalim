import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ProcessingAttempt(Base):
    """One explicit process/retry request. Also the idempotency record for PROCESS_REQUESTED.

    A partial unique index allows at most one QUEUED/RUNNING attempt per deposit.
    """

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
