from datetime import date

from pydantic import BaseModel


class PolicyHit(BaseModel):
    """One retrieved chunk, with everything needed to cite it."""

    chunk_id: str
    doc_id: str
    version: int
    ref: str  # "DEP-POLICY v3"
    title: str
    status: str  # ACTIVE | ARCHIVED
    sections: list[int]
    section_titles: list[str]
    effective_from: date
    effective_to: date | None
    superseded_by: str | None
    text: str
    score: float


class PolicySearchResult(BaseModel):
    query: str
    role: str
    include_archived: bool
    hits: list[PolicyHit]


class PolicyDocOut(BaseModel):
    doc_id: str
    version: int
    ref: str
    title: str
    status: str
    effective_from: date
    effective_to: date | None
    sections: list[str]
