import logging
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.kafka.producer import EventPublisher
from app.imports.events import deposit_imported
from app.imports.models import ImportBatch, ImportRowResult
from app.imports.parser import ParseResult
from app.imports.schemas import OUTCOMES, ImportAccepted, ImportBatchItem, ImportSummary, RowResultOut
from app.users.models import User

log = logging.getLogger(__name__)


class ImportPublishError(RuntimeError):
    def __init__(self, batch_id: uuid.UUID, cause: Exception) -> None:
        super().__init__(f"האצווה {batch_id} נשמרה, אך לא ניתן היה לשלוח את השורות לעיבוד: {cause}")
        self.batch_id = batch_id


async def create_import(
    session: AsyncSession,
    publisher: EventPublisher,
    user: User,
    filename: str,
    parsed: ParseResult,
) -> ImportAccepted:
    """Persist the batch and its invalid rows, then publish one DEPOSIT_IMPORTED per valid row."""
    batch = ImportBatch(id=uuid.uuid4(), uploaded_by=user.id, filename=filename, total_rows=parsed.total_rows)
    session.add(batch)
    await session.flush()  # batch must exist before row results reference it
    session.add_all(
        ImportRowResult(
            batch_id=batch.id,
            row_number=bad.row_number,
            deposit_id=bad.deposit_id,
            outcome="INVALID",
            reason=bad.reason,
        )
        for bad in parsed.invalid
    )
    await session.commit()  # commit before publishing: the consumer's FKs need the batch

    try:
        await publisher.publish_many(
            [(row.deposit_id, deposit_imported(row, batch.id, user.username)) for row in parsed.valid]
        )
    except Exception as exc:
        log.exception("Publishing batch %s failed", batch.id)
        raise ImportPublishError(batch.id, exc) from exc

    log.info("Batch %s: %d published, %d invalid", batch.id, len(parsed.valid), len(parsed.invalid))
    return ImportAccepted(
        batch_id=batch.id,
        total_rows=parsed.total_rows,
        published=len(parsed.valid),
        invalid=len(parsed.invalid),
    )


async def get_summary(session: AsyncSession, batch_id: uuid.UUID) -> ImportSummary | None:
    batch = await session.get(ImportBatch, batch_id)
    if batch is None:
        return None
    uploader = await session.get(User, batch.uploaded_by)
    results = (
        await session.scalars(
            select(ImportRowResult).where(ImportRowResult.batch_id == batch_id).order_by(ImportRowResult.row_number)
        )
    ).all()
    counts = {o: sum(1 for r in results if r.outcome == o) for o in OUTCOMES}
    pending = batch.total_rows - len(results)
    return ImportSummary(
        batch_id=batch.id,
        filename=batch.filename,
        uploaded_by=uploader.username if uploader else "?",
        total_rows=batch.total_rows,
        accepted=counts["ACCEPTED"],
        duplicates=counts["DUPLICATE"],
        conflicts=counts["CONFLICT"],
        invalid=counts["INVALID"],
        pending=pending,
        complete=pending == 0,
        rows=[RowResultOut.model_validate(r, from_attributes=True) for r in results],
    )


async def list_batches(session: AsyncSession) -> list[ImportBatchItem]:
    invalid_counts = (
        select(ImportRowResult.batch_id, func.count().label("n"))
        .where(ImportRowResult.outcome == "INVALID")
        .group_by(ImportRowResult.batch_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(ImportBatch, User.username, func.coalesce(invalid_counts.c.n, 0))
            .join(User, User.id == ImportBatch.uploaded_by)
            .outerjoin(invalid_counts, invalid_counts.c.batch_id == ImportBatch.id)
            .order_by(ImportBatch.created_at.desc())
        )
    ).all()
    return [
        ImportBatchItem(
            batch_id=b.id,
            filename=b.filename,
            uploaded_by=username,
            created_at=b.created_at,
            total_rows=b.total_rows,
            invalid=n,
        )
        for b, username, n in rows
    ]
