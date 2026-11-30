"""Extract [DOC-ID vN §S] citations from an answer and keep only verified ones.

A citation is verified when a chunk of that document version covering that section was
actually returned by search_policies in this request. Anything else is dropped, so the
UI never shows a source the model did not really see.
"""

import re
from dataclasses import dataclass

from app.policies.schemas import PolicyHit

CITATION_RE = re.compile(r"\[\s*(DEP-[A-Z]+)\s+v(\d+)\s*§\s*(\d+)\s*\]")


@dataclass(frozen=True)
class Citation:
    doc_id: str
    version: int
    section: int
    ref: str  # "DEP-POLICY v3"
    title: str
    section_title: str
    status: str
    label: str  # "DEP-POLICY v3 §2"


def extract_citations(answer: str, retrieved: list[PolicyHit]) -> tuple[list[Citation], list[str]]:
    """Returns (verified citations in order of first appearance, dropped labels)."""
    available: dict[tuple[str, int, int], Citation] = {}
    for hit in retrieved:
        for number, title in zip(hit.sections, hit.section_titles, strict=False):
            key = (hit.doc_id, hit.version, number)
            available.setdefault(
                key,
                Citation(hit.doc_id, hit.version, number, hit.ref, hit.title, title, hit.status, f"{hit.ref} §{number}"),
            )

    verified: list[Citation] = []
    dropped: list[str] = []
    for m in CITATION_RE.finditer(answer):
        key = (m.group(1), int(m.group(2)), int(m.group(3)))
        label = f"{key[0]} v{key[1]} §{key[2]}"
        if key in available:
            if available[key] not in verified:
                verified.append(available[key])
        elif label not in dropped:
            dropped.append(label)
    return verified, dropped
