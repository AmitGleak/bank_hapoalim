from typing import Annotated

from fastapi import APIRouter, Query

from app.core.config import get_settings
from app.policies.documents import load_policies
from app.policies.schemas import PolicyDocOut, PolicySearchResult
from app.policies.search import search_policies
from app.users.dependencies import CurrentUser

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("", response_model=list[PolicyDocOut])
async def list_policies(user: CurrentUser) -> list[PolicyDocOut]:
    """Policy documents the caller's role may read (all versions)."""
    return [
        PolicyDocOut(
            doc_id=d.doc_id,
            version=d.version,
            ref=d.ref,
            title=d.title,
            status=d.status,
            effective_from=d.effective_from,
            effective_to=d.effective_to,
            sections=[f"§{s.number} {s.title}" for s in d.sections],
        )
        for d in load_policies(get_settings().policies_dir)
        if user.role in d.allowed_roles
    ]


@router.get("/search", response_model=PolicySearchResult)
async def search(
    user: CurrentUser,
    q: Annotated[str, Query(min_length=1, max_length=500)],
    include_archived: bool = False,
) -> PolicySearchResult:
    """Raw retrieval, exactly what the agent's search_policies tool receives."""
    hits = await search_policies(q, user.role, include_archived=include_archived)
    return PolicySearchResult(query=q, role=user.role, include_archived=include_archived, hits=hits)
