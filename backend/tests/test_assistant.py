"""Agent wiring with a scripted runner: no Anthropic API calls.

The stub stands in for the model: it calls the real tool functions (real DB, real
Elasticsearch, real permissions) and then "answers". This tests everything around the
model: tool permissions, the trace, citation verification, refusal handling, the route.
"""

from types import SimpleNamespace

import pytest

from app.assistant.citations import extract_citations
from app.assistant.prompts import DEPOSIT_NOT_FOUND, NOT_CONFIGURED, REFUSAL_ANSWER, SYSTEM_PROMPT
from app.main import app
from app.policies.schemas import PolicyHit
from tests.conftest import as_user, upload_sample

pytestmark = pytest.mark.usefixtures("policy_index")


def message(text: str, stop_reason: str = "end_turn"):
    return SimpleNamespace(
        content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=100, output_tokens=20),
    )


def scripted(*steps, answer: str, stop_reason: str = "end_turn", seen: dict | None = None):
    """A runner factory: run `steps` (async fns taking the ToolSet), then yield the answer."""

    def factory(tools, params):
        if seen is not None:
            seen.update(params)

        async def run():
            for step in steps:
                await step(tools)
                yield message("", "tool_use")
            yield message(answer, stop_reason)

        return run()

    return factory


@pytest.fixture
async def processed(client, drain):
    batch_id = (await upload_sample(client))["batch_id"]
    await drain()
    for user in ("banker", "manager"):
        await client.post(f"/imports/{batch_id}/process", headers=as_user(user))
    await drain()


@pytest.fixture
def use_runner():
    def set_runner(factory):
        app.state.assistant_runner_factory = factory

    yield set_runner
    app.state.assistant_runner_factory = None


async def ask(client, user, question, deposit_id=None):
    body = {"question": question, **({"deposit_id": deposit_id} if deposit_id else {})}
    return await client.post("/assistant/ask", json=body, headers=as_user(user))


async def test_combined_question_uses_both_tools_and_verified_citations(client, processed, use_runner):
    seen: dict = {}
    use_runner(
        scripted(
            lambda t: t.get_deposit("d1002"),
            lambda t: t.search_policies("סף לבדיקה ידנית להפקדה בשקלים"),
            answer="D1002 הועברה לבדיקה כי סכומה 50,000 ש״ח [DEP-POLICY v3 §2]. [DEP-POLICY v9 §1]",
            seen=seen,
        )
    )
    resp = await ask(client, "banker", "למה D1002 הועברה לבדיקה?", deposit_id="D1002")
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert [t["tool"] for t in body["trace"]] == ["get_deposit", "search_policies"]
    assert body["trace"][0]["input"] == {"deposit_id": "D1002"} and body["trace"][0]["ok"]
    assert "REVIEW_REQUIRED" in body["trace"][0]["summary"]
    assert [c["label"] for c in body["citations"]] == ["DEP-POLICY v3 §2"]
    assert body["citations"][0]["status"] == "ACTIVE"
    assert body["dropped_citations"] == ["DEP-POLICY v9 §1"]  # never retrieved -> not shown as a source
    assert body["model"] == "claude-haiku-5-5"
    assert body["usage"] == {"input_tokens": 300, "output_tokens": 60}

    # request shape sent to the model
    assert seen["model"] == "claude-haiku-5-5" and seen["system"] == SYSTEM_PROMPT
    assert seen["thinking"] == {"type": "adaptive"} and seen["output_config"] == {"effort": "medium"}
    assert "selected_deposit: D1002" in seen["messages"][-1]["content"]
    assert "role: banker, branch: NORTH" in seen["messages"][-1]["content"]


async def test_tools_are_read_only():
    from app.assistant.agent import build_runner_tools
    from app.assistant.tools import ToolSet

    names = {t.name for t in build_runner_tools(ToolSet(user=None, session=None))}  # type: ignore[arg-type]
    assert names == {"get_deposit", "search_policies"}


async def test_other_branch_deposit_is_not_found(client, processed, use_runner):
    use_runner(scripted(lambda t: t.get_deposit("D1003"), answer="ההפקדה לא נמצאה."))
    body = (await ask(client, "banker", "מה הסטטוס של D1003?")).json()
    assert body["trace"][0]["ok"] is False

    captured = {}

    async def step(t):
        captured["result"] = await t.get_deposit("D1003")

    use_runner(scripted(step, answer="..."))
    await ask(client, "banker", "מה הסטטוס של D1003?")
    assert DEPOSIT_NOT_FOUND in captured["result"] and "SOUTH" not in captured["result"]

    await ask(client, "manager", "מה הסטטוס של D1003?")
    assert '"found": true' in captured["result"] and "COMPLETED" in captured["result"]


async def test_restricted_policy_never_reaches_the_banker(client, use_runner):
    captured = {}

    async def step(t):
        captured["result"] = await t.search_policies("מהו קוד הניתוב לצוות הבדיקה?")

    use_runner(scripted(step, answer="המידע אינו זמין בנהלים."))
    body = (await ask(client, "banker", "מהו קוד הניתוב?")).json()
    assert "RTG-SOUTH-4471" not in captured["result"] and "DEP-MANAGER" not in captured["result"]
    assert body["citations"] == []

    await ask(client, "manager", "מהו קוד הניתוב?")
    assert "RTG-SOUTH-4471" in captured["result"]


async def test_refusal_is_handled(client, use_runner):
    use_runner(scripted(answer="", stop_reason="refusal"))
    body = (await ask(client, "banker", "שאלה")).json()
    assert body["answer"] == REFUSAL_ANSWER and body["stop_reason"] == "refusal"


async def test_not_configured_without_key(client):
    app.state.assistant_runner_factory = None
    resp = await ask(client, "banker", "שאלה")
    assert resp.status_code == 503 and resp.json()["detail"] == NOT_CONFIGURED


async def test_identity_required(client):
    assert (await client.post("/assistant/ask", json={"question": "x"})).status_code == 401


def test_extract_citations_only_keeps_retrieved_sections():
    hit = PolicyHit(
        chunk_id="c",
        doc_id="DEP-POLICY",
        version=2,
        ref="DEP-POLICY v2",
        title="t",
        status="ARCHIVED",
        sections=[2, 3],
        section_titles=["סף", "מתחת לסף"],
        effective_from="2025-01-01",
        effective_to="2026-10-31",
        superseded_by="DEP-POLICY v3",
        text="...",
        score=1.0,
    )
    answer = "פעם הסף היה 75,000 [DEP-POLICY v2 §2] וגם [ DEP-POLICY  v2 § 3 ] ושוב [DEP-POLICY v2 §2] [DEP-OPS v1 §4]"
    cited, dropped = extract_citations(answer, [hit])
    assert [c.label for c in cited] == ["DEP-POLICY v2 §2", "DEP-POLICY v2 §3"]
    assert cited[0].status == "ARCHIVED"
    assert dropped == ["DEP-OPS v1 §4"]
