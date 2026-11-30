import uuid

from fastapi import APIRouter, HTTPException, Request, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.database import SessionDep
from app.imports import service
from app.imports.parser import WorkbookError, parse_workbook
from app.imports.schemas import ImportAccepted, ImportBatchItem, ImportSummary
from app.users.dependencies import require_roles
from app.users.models import User

router = APIRouter(prefix="/imports", tags=["imports"])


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
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "הקובץ גדול מ-5MB")
    try:
        parsed = await run_in_threadpool(parse_workbook, content)
    except WorkbookError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    try:
        return await service.create_import(
            session, request.app.state.publisher, user, file.filename or "upload.xlsx", parsed
        )
    except service.ImportPublishError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc


@router.get("", response_model=list[ImportBatchItem])
async def list_imports(session: SessionDep, _user: User = require_roles("ops")) -> list[ImportBatchItem]:
    return await service.list_batches(session)


@router.get("/{batch_id}", response_model=ImportSummary)
async def get_import(
    batch_id: uuid.UUID,
    session: SessionDep,
    _user: User = require_roles("ops"),
) -> ImportSummary:
    summary = await service.get_summary(session, batch_id)
    if summary is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "אצוות הקליטה לא נמצאה")
    return summary
