import logging
from dataclasses import asdict

import anthropic
from fastapi import APIRouter, HTTPException, Request, status

from app.assistant import agent
from app.assistant.prompts import NOT_CONFIGURED
from app.assistant.schemas import AskRequest, AskResponse
from app.core.database import SessionDep
from app.users.dependencies import CurrentUser

log = logging.getLogger(__name__)
router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/ask", response_model=AskResponse)
async def ask(body: AskRequest, request: Request, session: SessionDep, user: CurrentUser) -> AskResponse:
    """Ask the read-only banker assistant. Tools run with the caller's permissions."""
    # Tests (and alternative transports) can inject a runner factory on app.state.
    runner_factory = getattr(request.app.state, "assistant_runner_factory", None)
    try:
        result = await agent.ask(
            body.question,
            user,
            session,
            deposit_id=body.deposit_id.strip().upper() if body.deposit_id else None,
            history=[agent.ChatTurn(t.role, t.content) for t in body.history],
            runner_factory=runner_factory,
        )
    except agent.AssistantNotConfigured as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NOT_CONFIGURED) from exc
    except anthropic.RateLimitError as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "שירות ה-AI עמוס כרגע. נסו שוב בעוד רגע.") from exc
    except anthropic.AuthenticationError as exc:
        log.error("Anthropic authentication failed (check ANTHROPIC_API_KEY)")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NOT_CONFIGURED) from exc
    except anthropic.APIConnectionError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "אין חיבור לשירות ה-AI.") from exc
    except anthropic.APIStatusError as exc:
        log.error("Anthropic API error %s: %s", exc.status_code, exc.message)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "שירות ה-AI החזיר שגיאה.") from exc

    return AskResponse(
        answer=result.answer,
        citations=[asdict(c) for c in result.citations],
        dropped_citations=result.dropped_citations,
        trace=[asdict(t) for t in result.trace],
        model=result.model,
        stop_reason=result.stop_reason,
        iterations=result.iterations,
        usage=result.usage,
    )
