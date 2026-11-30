import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.core.database import SessionDep
from app.deposits import service
from app.deposits.schemas import DepositDetail, DepositList, HistoryOut, Status
from app.users.dependencies import CurrentUser

router = APIRouter(prefix="/deposits", tags=["deposits"])


@router.get("", response_model=DepositList)
async def list_deposits(
    session: SessionDep,
    user: CurrentUser,
    status_: Annotated[Status | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=64, description="Deposit ID search (substring)")] = None,
    batch_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DepositList:
    return await service.list_deposits(
        session, user, status=status_, q=q, batch_id=batch_id, limit=limit, offset=offset
    )


@router.get("/{deposit_id}", response_model=DepositDetail)
async def get_deposit(deposit_id: str, session: SessionDep, user: CurrentUser) -> DepositDetail:
    deposit = await service.get_scoped_deposit(session, deposit_id, user)
    if deposit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deposit not found")
    return await service.get_deposit_detail(session, deposit, user)


@router.get("/{deposit_id}/history", response_model=list[HistoryOut])
async def get_history(deposit_id: str, session: SessionDep, user: CurrentUser) -> list[HistoryOut]:
    if await service.get_scoped_deposit(session, deposit_id, user) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Deposit not found")
    return await service.get_history(session, deposit_id)
