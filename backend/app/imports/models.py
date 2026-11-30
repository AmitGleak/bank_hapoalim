import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str]
    total_rows: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ImportRowResult(Base):
    """Outcome of one spreadsheet row. PK (batch_id, row_number) makes redelivery idempotent."""

    __tablename__ = "import_row_results"

    batch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("import_batches.id"), primary_key=True)
    row_number: Mapped[int] = mapped_column(primary_key=True)
    deposit_id: Mapped[str | None]
    outcome: Mapped[str]  # ACCEPTED | DUPLICATE | CONFLICT | INVALID
    reason: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
