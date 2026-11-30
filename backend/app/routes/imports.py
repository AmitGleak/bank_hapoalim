import logging
import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import func, select

from app import events
from app.auth import SessionDep, require_roles
from app.config import get_settings
from app.ingest import WorkbookError, parse_workbook
from app.kafka_producer import EventPublisher
from app.models import Deposit, ImportBatch, ImportRowResult, User
from app.process_service import PublishError, queue_attempts

log = logging.getLogger(__name__)
router = APIRouter(prefix="/imports", tags=["imports"])

Outcome = Literal["ACCEPTED", "DUPLICATE", "CONFLICT", "INVALID"]


class ImportAccepted(BaseModel):
    batch_id: uuid.UUID
    total_rows: int
    published: int
    invalid: int


class RowResultOut(BaseModel):
    row_number: int
    deposit_id: str | None
    outcome: Outcome
    reason: str | None


class ImportSummary(BaseModel):
    batch_id: uuid.UUID
    filename: str
    uploaded_by: str
    total_rows: int
    accepted: int
    duplicates: int
    conflicts: int
    invalid: int
    pending: int  # published rows the consumer has not handled yet
    complete: bool
    rows: list[RowResultOut]


@router.post("", status_code=status.HTTP_202_ACCEPTED, response_model=ImportAccepted)
async def import_deposits(
    file: UploadFile,
    request: Request,
    session: SessionDep,
    user: User = require_roles("ops"),
) -> ImportAccepted:
    settings = get_settings()
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File too large")
    try:
        parsed = await run_in_threadpool(parse_workbook, content)
    except WorkbookError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc

    # 1. Persist the batch and the rows rejected by validation (they never reach Kafka).
    batch = ImportBatch(
        id=uuid.uuid4(),
        uploaded_by=user.id,
        filename=file.filename or "upload.xlsx",
        total_rows=parsed.total_rows,
    )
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

    # 2. One DEPOSIT_IMPORTED event per valid row, keyed by deposit_id.
    publisher: EventPublisher = request.app.state.publisher
    try:
        await publisher.publish_many(
            [(row.deposit_id, events.deposit_imported(row, batch.id, user.username)) for row in parsed.valid]
        )
    except Exception as exc:
        log.exception("Publishing batch %s failed", batch.id)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"Batch {batch.id} saved but events could not be published: {exc}",
        ) from exc

    log.info("Batch %s: %d published, %d invalid", batch.id, len(parsed.valid), len(parsed.invalid))
    return ImportAccepted(
        batch_id=batch.id,
        total_rows=parsed.total_rows,
        published=len(parsed.valid),
        invalid=len(parsed.invalid),
    )


@router.get("/{batch_id}", response_model=ImportSummary)
async def get_import(
    batch_id: uuid.UUID,
    session: SessionDep,
    _user: User = require_roles("ops"),
) -> ImportSummary:
    batch = await session.get(ImportBatch, batch_id)
    if batch is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Batch not found")
    uploader = await session.get(User, batch.uploaded_by)
    results = (
        await session.scalars(
            select(ImportRowResult).where(ImportRowResult.batch_id == batch_id).order_by(ImportRowResult.row_number)
        )
    ).all()
    counts = {o: sum(1 for r in results if r.outcome == o) for o in ("ACCEPTED", "DUPLICATE", "CONFLICT", "INVALID")}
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


class ProcessQueued(BaseModel):
    batch_id: uuid.UUID
    branch_id: str
    queued: list[str]
    already_in_flight: list[str]


@router.post("/{batch_id}/process", status_code=status.HTTP_202_ACCEPTED, response_model=ProcessQueued)
async def process_batch(
    batch_id: uuid.UUID,
    request: Request,
    session: SessionDep,
    user: User = require_roles("banker", "manager"),
) -> ProcessQueued:
    """Explicit banker action: queue processing for this batch's PENDING deposits in the caller's branch."""
    if await session.get(ImportBatch, batch_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Batch not found")
    pending = (
        await session.scalars(
            select(Deposit)
            .where(Deposit.batch_id == batch_id)
            .where(Deposit.branch_id == user.branch_id)  # branch scope enforced server-side
            .where(Deposit.status == "PENDING")
            .order_by(Deposit.deposit_id)
        )
    ).all()
    try:
        result = await queue_attempts(session, request.app.state.publisher, user, list(pending), "PROCESS")
    except PublishError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Could not queue processing: {exc}") from exc
    log.info("%s queued %d deposits of batch %s", user.username, len(result.queued), batch_id)
    return ProcessQueued(
        batch_id=batch_id,
        branch_id=user.branch_id,
        queued=result.queued,
        already_in_flight=result.already_in_flight,
    )


@router.get("", response_model=list[ImportAccepted])
async def list_imports(session: SessionDep, _user: User = require_roles("ops")) -> list[ImportAccepted]:
    invalid_counts = (
        select(ImportRowResult.batch_id, func.count().label("n"))
        .where(ImportRowResult.outcome == "INVALID")
        .group_by(ImportRowResult.batch_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(ImportBatch, func.coalesce(invalid_counts.c.n, 0))
            .outerjoin(invalid_counts, invalid_counts.c.batch_id == ImportBatch.id)
            .order_by(ImportBatch.created_at.desc())
        )
    ).all()
    return [
        ImportAccepted(batch_id=b.id, total_rows=b.total_rows, published=b.total_rows - n, invalid=n)
        for b, n in rows
    ]
