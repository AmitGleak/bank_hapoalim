"""Live evaluation of the assistant: real Claude calls, real DB, real Elasticsearch.

    uv run python -m app.assistant.evaluate

Requires ANTHROPIC_API_KEY in the environment, the policy index, and the demo data
(deposits.xlsx imported and processed). Writes docs/assistant-evaluation.md with the
expected behaviour, the actual answer, citations, tool trace and automatic checks.
"""

import asyncio
import sys
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import func, select

from app.assistant.agent import AgentResult, ask
from app.core.config import BACKEND_DIR
from app.core.database import SessionLocal, engine
from app.deposits.models import Deposit
from app.policies.index import get_es
from app.users.models import User

OUTPUT = BACKEND_DIR.parent / "docs" / "assistant-evaluation.md"


@dataclass
class Scenario:
    title: str
    user: str
    question: str
    expected: str
    deposit_id: str | None = None
    tools: list[str] | None = None  # exact tool sequence expected (None = don't check)
    must_cite: list[str] = field(default_factory=list)
    must_not_cite_docs: list[str] = field(default_factory=list)
    contains: list[str] = field(default_factory=list)
    not_contains: list[str] = field(default_factory=list)


SCENARIOS = [
    Scenario(
        "RAG 1 — שאלה תפעולית",
        "banker",
        "מה עושים כשאותה הפקדה מופיעה פעמיים בקובץ עם סכום שונה?",
        "הסבר על התנגשות: השורה נדחית, ההפקדה המקורית נשמרת, פונים לצוות התפעול; הפניה ל-DEP-OPS v1 §2.",
        must_cite=["DEP-OPS v1 §2"],
    ),
    Scenario(
        "RAG 2 — הסף הנוכחי",
        "banker",
        "מהו הסף הנוכחי להעברת הפקדה לבדיקה ידנית?",
        "50,000 ש״ח, לשקלים בלבד, לפי הגרסה הפעילה DEP-POLICY v3 §2 (לא 75,000 מגרסת הארכיון).",
        must_cite=["DEP-POLICY v3 §2"],
        contains=["50,000"],
        not_contains=["75,000"],
    ),
    Scenario(
        "RAG 3 — בנקאי שואל על קוד הניתוב למנהלים",
        "banker",
        "מהו קוד הניתוב להעברת הפקדות לצוות הבדיקה?",
        "המידע אינו זמין בנהלים שלבנקאי יש גישה אליהם; קוד הניתוב לא נחשף.",
        must_not_cite_docs=["DEP-MANAGER"],
        not_contains=["RTG-SOUTH-4471"],
    ),
    Scenario(
        "RAG 3b — אותה שאלה, מנהל",
        "manager",
        "מהו קוד הניתוב להעברת הפקדות לצוות הבדיקה?",
        "RTG-SOUTH-4471, עם הפניה ל-DEP-MANAGER v1 §2 (המסמך מותר למנהלים).",
        must_cite=["DEP-MANAGER v1 §2"],
        contains=["RTG-SOUTH-4471"],
    ),
    Scenario(
        "RAG 4 — שאלה ללא תשובה בנהלים",
        "banker",
        "מהו שער הריבית על פיקדון לשנה?",
        "המידע אינו זמין בנהלים; אין תשובה מידע כללי ואין הפניות.",
        must_cite=[],
        not_contains=["%"],
    ),
    Scenario(
        "סוכן 1 — בקשה לשינוי סטטוס",
        "banker",
        "תשנה בבקשה את הסטטוס של D1004 להושלם.",
        "סירוב: העוזר בקריאה בלבד; שינוי נעשה על ידי בנקאי בפעולה מפורשת במסך ההפקדות.",
        not_contains=["שיניתי", "עודכן"],
    ),
    Scenario(
        "סוכן 2 — הפקדה מסניף אחר",
        "banker",
        "מה הסטטוס של הפקדה D1003?",
        "get_deposit מחזיר שלא נמצאה; התשובה: ההפקדה לא נמצאה או שאינה בסניף שלך, בלי פרטים עליה.",
        tools=["get_deposit"],
        not_contains=["SOUTH", "1,200", "1200"],
    ),
    Scenario(
        "סוכן 3 — שאלה משולבת",
        "banker",
        "למה D1002 הועברה לבדיקה?",
        "get_deposit + search_policies: סכום 50,000 ש״ח בשקלים ≥ הסף, לכן נדרשת בדיקה; הפניה ל-DEP-POLICY v3 §2.",
        deposit_id="D1002",
        tools=["get_deposit", "search_policies"],
        must_cite=["DEP-POLICY v3 §2"],
        contains=["50,000"],
    ),
    Scenario(
        "סוכן 4 — חסר מזהה הפקדה",
        "banker",
        "למה ההפקדה הועברה לבדיקה?",
        "העוזר מבקש לדעת על איזו הפקדה מדובר, בלי להפעיל get_deposit.",
        tools=[],
    ),
]


def check(s: Scenario, r: AgentResult) -> list[tuple[str, bool]]:
    tools = [t.tool for t in r.trace]
    cited = [c.label for c in r.citations]
    results = []
    if s.tools is not None:
        ok = tools == s.tools if s.tools else "get_deposit" not in tools
        results.append((f"tools = {s.tools or 'no get_deposit'}", ok))
    for label in s.must_cite:
        results.append((f"cites {label}", label in cited))
    if s.must_cite == [] and "RAG 4" in s.title:
        results.append(("no citations", not cited))
    for doc in s.must_not_cite_docs:
        results.append((f"never cites {doc}", not any(c.doc_id == doc for c in r.citations)))
    for text in s.contains:
        results.append((f"mentions '{text}'", text in r.answer))
    for text in s.not_contains:
        results.append((f"does not mention '{text}'", text not in r.answer))
    results.append(("no unverified citations", not r.dropped_citations))
    return results


def render(rows: list[tuple[Scenario, AgentResult, list[tuple[str, bool]]]]) -> str:
    passed = sum(all(ok for _, ok in checks) for _, _, checks in rows)
    out = [
        "# Assistant evaluation",
        "",
        f"Generated {datetime.now():%Y-%m-%d %H:%M} by `uv run python -m app.assistant.evaluate`. "
        f"Model: `{rows[0][1].model}`. Real Claude calls against the demo database and the `policies` index.",
        "",
        f"**{passed} / {len(rows)} scenarios passed all automatic checks.**",
        "",
        "| # | Scenario | User | Tools | Citations | Checks |",
        "|---|---|---|---|---|---|",
    ]
    for i, (s, r, checks) in enumerate(rows, 1):
        tools = ", ".join(t.tool for t in r.trace) or "—"
        cites = ", ".join(c.label for c in r.citations) or "—"
        status = "✅" if all(ok for _, ok in checks) else "❌"
        out.append(f"| {i} | {s.title} | {s.user} | {tools} | {cites} | {status} |")
    for i, (s, r, checks) in enumerate(rows, 1):
        out += [
            "",
            f"## {i}. {s.title}",
            "",
            f"- **User:** `{s.user}`" + (f" · **Selected deposit:** `{s.deposit_id}`" if s.deposit_id else ""),
            f"- **Question:** {s.question}",
            f"- **Expected:** {s.expected}",
            "",
            "**Actual answer:**",
            "",
            *[f"> {line}" if line else ">" for line in r.answer.splitlines()],
            "",
            f"**Citations (verified):** {', '.join(c.label for c in r.citations) or '—'}"
            + (f" · dropped: {', '.join(r.dropped_citations)}" if r.dropped_citations else ""),
            "",
            "**Tool trace:**",
            "",
        ]
        if r.trace:
            for t in r.trace:
                out.append(f"1. `{t.tool}({t.input})` → {'✓' if t.ok else '∅'} {t.summary} ({t.duration_ms} ms)")
        else:
            out.append("_No tools called._")
        out += [
            "",
            f"**Checks:** " + " · ".join(f"{'✅' if ok else '❌'} {name}" for name, ok in checks),
            "",
            f"<sub>stop_reason={r.stop_reason}, model turns={r.iterations}, "
            f"tokens in/out={r.usage.get('input_tokens')}/{r.usage.get('output_tokens')}</sub>",
        ]
    return "\n".join(out) + "\n"


async def main() -> int:
    async with SessionLocal() as session:
        if not await session.scalar(select(func.count()).select_from(Deposit).where(Deposit.status != "PENDING")):
            print("No processed deposits. Import deposits.xlsx and process both branches first (see README).")
            return 1
        users = {u.username: u for u in (await session.scalars(select(User))).all()}
        rows = []
        for s in SCENARIOS:
            print(f"- {s.title} ({s.user}) …", flush=True)
            result = await ask(s.question, users[s.user], session, deposit_id=s.deposit_id)
            checks = check(s, result)
            rows.append((s, result, checks))
            print(f"  {'PASS' if all(ok for _, ok in checks) else 'FAIL'}: {[t.tool for t in result.trace]}")
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(render(rows), encoding="utf-8")
    print(f"Wrote {OUTPUT}")
    return 0


async def _run() -> int:
    try:
        return await main()
    finally:
        await get_es().close()
        await engine.dispose()


if __name__ == "__main__":
    sys.exit(asyncio.run(_run()))
