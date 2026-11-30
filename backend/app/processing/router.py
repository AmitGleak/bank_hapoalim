"""Explicit banker actions that start processing. Both are limited to the caller's branch."""

import logging
import uuid

from fastapi import APIRouter, HTTPException, Request, status

from app.core.database import SessionDep
from app.deposits.service import get_scoped_deposit
from app.imports.models import ImportBatch
from app.processing import service
from app.processing.schemas import ProcessQueued, RetryQueued
from app.users.dependencies import require_roles
from app.users.models import User

log = logging.getLogger(__name__)
router = APIRouter(tags=["processing"])


@router.post("/imports/{batch_id}/process", status_code=status.HTTP_202_ACCEPTED, response_model=ProcessQueued)
async def process_batch(
    batch_id: uuid.UUID,
    request: Request,
    session: SessionDep,
    user: User = require_roles("banker", "manager"),
) -> ProcessQueued:
    """Queue processing for this batch's PENDING deposits in the caller's branch."""
    if await session.get(ImportBatch, batch_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Batch not found")
    pending = await service.pending_in_branch(session, batch_id, user)
    try:
        result = await service.queue_attempts(session, request.app.state.publisher, user, pending, "PROCESS")
    except service.PublishError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Could not queue processing: {exc}") from exc
    log.info("%s queued %d deposits of batch %s", user.username, len(result.queued), batch_id)
    return ProcessQueued(
        batch_id=batch_id,
        branch_id=user.branch_id,
        queued=result.queued,
        already_in_flight=result.already_in_flight,
    )


@router.post("/deposits/{deposit_id}/retry", status_code=status.HTTP_202_ACCEPTED, response_model=RetryQueued)
async def retry_deposit(
    deposit_id: str,
    request: Request,
    session: SessionDep,
    user: User = require_roles("banker", "manager"),
) -> RetryQueued:
    """Retry a FAILED deposit in the caller's branch."""
    deposit = await get_scoped_deposit(session, deposit_id, user)
    if deposit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deposit not found")
    if deposit.status != "FAILED":
        raise HTTPException(status.HTTP_409_CONFLICT, f"Only FAILED deposits can be retried (status is {deposit.status})")
    try:
        result = await service.queue_attempts(session, request.app.state.publisher, user, [deposit], "RETRY")
    except service.PublishError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Could not queue retry: {exc}") from exc
    if not result.queued:
        raise HTTPException(status.HTTP_409_CONFLICT, "A processing attempt for this deposit is already in flight")
    return RetryQueued(deposit_id=deposit_id, attempt_id=result.attempt_ids[deposit_id])
