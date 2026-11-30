from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatTurnIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    deposit_id: str | None = Field(default=None, max_length=64)
    history: list[ChatTurnIn] = Field(default_factory=list, max_length=10)


class CitationOut(BaseModel):
    label: str  # "DEP-POLICY v3 §2"
    doc_id: str
    version: int
    section: int
    title: str
    section_title: str
    status: str  # ACTIVE | ARCHIVED


class TraceEntryOut(BaseModel):
    tool: str
    input: dict[str, Any]
    ok: bool
    summary: str
    duration_ms: int


class AskResponse(BaseModel):
    answer: str
    citations: list[CitationOut]
    dropped_citations: list[str]
    trace: list[TraceEntryOut]
    model: str
    stop_reason: str | None
    iterations: int
    usage: dict[str, int]
