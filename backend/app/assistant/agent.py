"""The banker assistant: Claude Haiku 5.5 with two read-only tools, via the SDK tool runner.

The loop runs inside this API (not a hosted agent) because the tools must execute with
the caller's server-side identity and DB session.
"""

import logging
import os
from collections.abc import AsyncIterable, Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import anthropic
from anthropic import beta_async_tool
from sqlalchemy.ext.asyncio import AsyncSession

from app.assistant.citations import Citation, extract_citations
from app.assistant.prompts import REFUSAL_ANSWER, SYSTEM_PROMPT, TRUNCATED_NOTE
from app.assistant.tools import ToolSet, TraceEntry
from app.core.config import get_settings
from app.users.models import User

log = logging.getLogger(__name__)


class AssistantNotConfigured(RuntimeError):
    """No Anthropic credentials in the process environment."""


@dataclass
class ChatTurn:
    role: str  # "user" | "assistant"
    content: str


@dataclass
class AgentResult:
    answer: str
    citations: list[Citation]
    dropped_citations: list[str]
    trace: list[TraceEntry]
    model: str
    stop_reason: str | None
    iterations: int
    usage: dict[str, int] = field(default_factory=dict)


_client: anthropic.AsyncAnthropic | None = None


def get_client() -> anthropic.AsyncAnthropic:
    """Lazily created client. The key comes from the environment only (never from .env)."""
    global _client
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise AssistantNotConfigured()
    if _client is None:
        _client = anthropic.AsyncAnthropic()
    return _client


# (tool set, request params) -> async iterable of messages, one per model turn
RunnerFactory = Callable[[ToolSet, dict[str, Any]], AsyncIterable[Any]]


def sdk_runner(tools: ToolSet, params: dict[str, Any]) -> AsyncIterable[Any]:
    return get_client().beta.messages.tool_runner(**params)


def build_runner_tools(tools: ToolSet) -> list:
    """Wrap the per-request tool functions for the SDK tool runner (schemas from signatures)."""

    @beta_async_tool
    async def get_deposit(deposit_id: str) -> str:
        """Read one deposit: status, amount, currency, branch, decision reason, policy reference and recent status history. Uses the current user's permissions; deposits from other branches are reported as not found.

        Args:
            deposit_id: The deposit identifier, for example D1002.
        """
        return await tools.get_deposit(deposit_id)

    @beta_async_tool
    async def search_policies(query: str, include_archived: bool = False) -> str:
        """Search the internal policy documents the current user may read. Returns passages with document id, version, status and section numbers to cite. Only active, currently effective versions are searched unless include_archived is true.

        Args:
            query: What to look for, in Hebrew or English, e.g. "סף לבדיקה ידנית להפקדה בשקלים".
            include_archived: Also search archived (superseded) versions. Use only for questions about history or earlier versions.
        """
        return await tools.search_policies(query, include_archived)

    return [get_deposit, search_policies]


def build_messages(
    question: str, user: User, deposit_id: str | None, history: list[ChatTurn], today: date
) -> list[dict[str, Any]]:
    context = [
        f"today: {today.isoformat()}",
        f"user: {user.username} (role: {user.role}, branch: {user.branch_id or 'all branches'})",
        f"selected_deposit: {deposit_id or 'none'}",
    ]
    turn = f"<context>\n" + "\n".join(context) + "\n</context>\n\n" + question.strip()
    messages: list[dict[str, Any]] = [{"role": t.role, "content": t.content} for t in history if t.content.strip()]
    messages.append({"role": "user", "content": turn})
    return messages


def final_text(message: Any) -> str:
    # Read by block type: with adaptive thinking the response can start with thinking blocks.
    return "\n".join(b.text for b in message.content if getattr(b, "type", None) == "text").strip()


async def ask(
    question: str,
    user: User,
    session: AsyncSession,
    *,
    deposit_id: str | None = None,
    history: list[ChatTurn] | None = None,
    runner_factory: RunnerFactory | None = None,
    today: date | None = None,
) -> AgentResult:
    """Run the agent loop. `runner_factory` defaults to the SDK tool runner (tests stub it)."""
    settings = get_settings()
    tools = ToolSet(user=user, session=session)
    params = {
        "model": settings.anthropic_model,
        "max_tokens": settings.assistant_max_tokens,
        "max_iterations": settings.assistant_max_iterations,
        "system": SYSTEM_PROMPT,
        "thinking": {"type": "adaptive"},
        "output_config": {"effort": "medium"},
        "tools": build_runner_tools(tools),
        "messages": build_messages(question, user, deposit_id, history or [], today or date.today()),
    }
    runner = (runner_factory or sdk_runner)(tools, params)

    usage = {"input_tokens": 0, "output_tokens": 0}
    last = None
    iterations = 0
    async for message in runner:
        iterations += 1
        last = message
        if getattr(message, "usage", None):
            usage["input_tokens"] += message.usage.input_tokens or 0
            usage["output_tokens"] += message.usage.output_tokens or 0

    stop_reason = getattr(last, "stop_reason", None)
    if last is None or stop_reason == "refusal":
        answer = REFUSAL_ANSWER
    else:
        answer = final_text(last)
        if stop_reason == "max_tokens":
            answer = f"{answer}\n{TRUNCATED_NOTE}".strip()
        elif stop_reason == "tool_use":
            # the iteration cap stopped the loop while the model still wanted a tool
            answer = answer or "לא הצלחתי להשלים את הבדיקה במספר הצעדים המותר. נסו לנסח את השאלה בצורה ממוקדת יותר."

    citations, dropped = extract_citations(answer, tools.retrieved)
    if dropped:
        log.warning("Dropped unverified citations: %s", dropped)
    log.info(
        "assistant user=%s tools=%s stop=%s iterations=%d usage=%s",
        user.username,
        [t.tool for t in tools.trace],
        stop_reason,
        iterations,
        usage,
    )
    return AgentResult(
        answer=answer,
        citations=citations,
        dropped_citations=dropped,
        trace=tools.trace,
        model=settings.anthropic_model,
        stop_reason=stop_reason,
        iterations=iterations,
        usage=usage,
    )

