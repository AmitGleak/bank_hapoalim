"""The agent's two read-only tools.

Tools are created per request as closures over the authenticated user and the request's
DB session: the model only chooses arguments, permissions always come from the server.
Every call is recorded in a trace that is returned to the UI.
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.assistant.prompts import DEPOSIT_NOT_FOUND, NO_POLICY_RESULTS
from app.deposits.service import get_history, get_scoped_deposit
from app.policies.schemas import PolicyHit
from app.policies.search import search_policies
from app.users.models import User


@dataclass
class TraceEntry:
    tool: str
    input: dict[str, Any]
    ok: bool
    summary: str
    duration_ms: int


@dataclass
class ToolSet:
    """Raw async tool functions plus everything they observed during the request."""

    user: User
    session: AsyncSession
    trace: list[TraceEntry] = field(default_factory=list)
    retrieved: list[PolicyHit] = field(default_factory=list)  # every chunk shown to the model

    async def get_deposit(self, deposit_id: str) -> str:
        started = time.perf_counter()
        deposit_id = deposit_id.strip().upper()
        deposit = await get_scoped_deposit(self.session, deposit_id, self.user)
        if deposit is None:
            result: dict[str, Any] = {"found": False, "deposit_id": deposit_id, "message": DEPOSIT_NOT_FOUND}
            summary = f"{deposit_id}: לא נמצאה או מחוץ לסניף"
        else:
            history = await get_history(self.session, deposit.deposit_id)
            result = {
                "found": True,
                "deposit": {
                    "deposit_id": deposit.deposit_id,
                    "customer_id": deposit.customer_id,
                    "branch_id": deposit.branch_id,
                    "amount": str(deposit.amount),
                    "currency": deposit.currency,
                    "received_date": deposit.received_date.isoformat(),
                    "status": deposit.status,
                    "decision_reason": deposit.decision_reason,
                    "policy_ref": deposit.policy_ref,
                    "updated_at": deposit.updated_at.isoformat(),
                },
                "recent_history": [
                    {"from": h.from_status, "to": h.to_status, "reason": h.reason, "by": h.actor, "at": h.at.isoformat()}
                    for h in history[-5:]
                ],
            }
            summary = f"{deposit.deposit_id}: {deposit.status}, {deposit.amount} {deposit.currency}"
        self._record("get_deposit", {"deposit_id": deposit_id}, result["found"], summary, started)
        return json.dumps(result, ensure_ascii=False)

    async def search_policies(self, query: str, include_archived: bool = False) -> str:
        started = time.perf_counter()
        hits = await search_policies(query, self.user.role, include_archived=include_archived)
        self.retrieved.extend(hits)
        result = {
            "results": [
                {
                    "document": h.ref,
                    "title": h.title,
                    "status": h.status,
                    "superseded_by": h.superseded_by,
                    "sections": [
                        {"section": n, "title": t} for n, t in zip(h.sections, h.section_titles, strict=False)
                    ],
                    "text": h.text,
                }
                for h in hits
            ],
        }
        if not hits:
            result["note"] = NO_POLICY_RESULTS
        summary = ", ".join(sorted({_cite_label(h) for h in hits})) or "אין תוצאות"
        self._record(
            "search_policies", {"query": query, "include_archived": include_archived}, bool(hits), summary, started
        )
        return json.dumps(result, ensure_ascii=False)

    def _record(self, tool: str, tool_input: dict, ok: bool, summary: str, started: float) -> None:
        self.trace.append(TraceEntry(tool, tool_input, ok, summary, int((time.perf_counter() - started) * 1000)))


def _cite_label(h: PolicyHit) -> str:
    sections = "/".join(f"§{n}" for n in h.sections) or "כותרת"
    return f"{h.ref} {sections}"
