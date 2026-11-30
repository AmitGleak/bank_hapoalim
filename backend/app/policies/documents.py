"""Load the policy Markdown files and turn them into indexable chunks.

Each file has YAML front matter (id, version, status, allowed_roles, effective dates)
and a body with numbered sections (`## 2. ...`). The body is split with chunk_by_char;
section headings are only used to label which section(s) each chunk covers, so answers
can cite "DEP-POLICY v3 §2".
"""

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import yaml

from app.policies.chunking import chunk_by_char

SECTION_RE = re.compile(r"^##\s+(\d+)\.\s*(.+?)\s*$", re.MULTILINE)
FRONT_MATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)


@dataclass(frozen=True)
class Section:
    number: int
    title: str
    start: int  # offset of the heading in the body
    end: int  # offset where the next section starts (or end of body)


@dataclass(frozen=True)
class PolicyDocument:
    doc_id: str
    version: int
    title: str
    status: str  # ACTIVE | ARCHIVED
    allowed_roles: list[str]
    effective_from: date
    effective_to: date | None
    body: str
    sections: list[Section]
    path: Path
    supersedes: str | None = None
    superseded_by: str | None = None

    @property
    def ref(self) -> str:
        return f"{self.doc_id} v{self.version}"


@dataclass(frozen=True)
class PolicyChunk:
    doc: PolicyDocument
    chunk_index: int
    text: str
    sections: list[int] = field(default_factory=list)
    section_titles: list[str] = field(default_factory=list)

    @property
    def chunk_id(self) -> str:
        return f"{self.doc.doc_id}-v{self.doc.version}-c{self.chunk_index}"

    @property
    def embedding_text(self) -> str:
        # short header so every chunk carries its document context
        return f"{self.doc.ref} {self.doc.title}\n{self.text}"


def _as_date(value: object) -> date | None:
    if value in (None, "", "null"):
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def parse_sections(body: str) -> list[Section]:
    matches = list(SECTION_RE.finditer(body))
    return [
        Section(
            number=int(m.group(1)),
            title=m.group(2),
            start=m.start(),
            end=matches[i + 1].start() if i + 1 < len(matches) else len(body),
        )
        for i, m in enumerate(matches)
    ]


def parse_policy(path: Path) -> PolicyDocument:
    raw = path.read_text(encoding="utf-8")
    match = FRONT_MATTER_RE.match(raw)
    if not match:
        raise ValueError(f"{path.name}: missing YAML front matter")
    meta = yaml.safe_load(match.group(1))
    body = raw[match.end() :]
    missing = [k for k in ("id", "version", "title", "status", "allowed_roles", "effective_from") if k not in meta]
    if missing:
        raise ValueError(f"{path.name}: front matter is missing {missing}")
    return PolicyDocument(
        doc_id=str(meta["id"]),
        version=int(meta["version"]),
        title=str(meta["title"]),
        status=str(meta["status"]).upper(),
        allowed_roles=[str(r) for r in meta["allowed_roles"]],
        effective_from=_as_date(meta["effective_from"]),  # type: ignore[arg-type]
        effective_to=_as_date(meta.get("effective_to")),
        body=body,
        sections=parse_sections(body),
        path=path,
        supersedes=meta.get("supersedes"),
        superseded_by=meta.get("superseded_by"),
    )


def load_policies(directory: Path) -> list[PolicyDocument]:
    docs = [parse_policy(p) for p in sorted(directory.glob("*.md"))]
    if not docs:
        raise FileNotFoundError(f"No policy documents found in {directory}")
    return docs


def sections_for_range(sections: list[Section], start: int, end: int) -> list[Section]:
    """Sections whose text overlaps the half-open range [start, end)."""
    return [s for s in sections if s.start < end and start < s.end]


def chunk_document(doc: PolicyDocument, chunk_size: int, chunk_overlap: int) -> list[PolicyChunk]:
    chunks = []
    for i, c in enumerate(chunk_by_char(doc.body.strip("\n"), chunk_size, chunk_overlap)):
        # offsets of the stripped text match the body after its leading newlines
        offset = len(doc.body) - len(doc.body.lstrip("\n"))
        covered = sections_for_range(doc.sections, c.start + offset, c.end + offset)
        chunks.append(
            PolicyChunk(
                doc=doc,
                chunk_index=i,
                text=c.text,
                sections=[s.number for s in covered],
                section_titles=[s.title for s in covered],
            )
        )
    return chunks
