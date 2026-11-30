"""chunk_by_char and chunk-to-section mapping (no Elasticsearch, no model)."""

import re
from decimal import Decimal

import pytest

from app.core.config import get_settings
from app.policies.chunking import chunk_by_char
from app.policies.documents import Section, chunk_document, load_policies, parse_sections, sections_for_range
from app.processing.rules import ILS_REVIEW_THRESHOLD


def test_windows_and_overlap():
    text = "abcdefghijklmnopqrstuvwxyz"  # 26 chars
    chunks = chunk_by_char(text, chunk_size=10, chunk_overlap=3)
    assert [c.text for c in chunks] == ["abcdefghij", "hijklmnopq", "opqrstuvwx", "vwxyz"]
    assert [(c.start, c.end) for c in chunks] == [(0, 10), (7, 17), (14, 24), (21, 26)]
    # consecutive chunks share exactly `overlap` characters
    assert chunks[0].text[-3:] == chunks[1].text[:3]


def test_short_text_and_exact_fit():
    assert [c.text for c in chunk_by_char("short", 10, 2)] == ["short"]
    assert [c.text for c in chunk_by_char("0123456789", 10, 2)] == ["0123456789"]
    assert chunk_by_char("", 10, 2) == []


def test_every_character_is_covered():
    text = "x" * 1003
    chunks = chunk_by_char(text, 400, 60)
    assert chunks[0].start == 0 and chunks[-1].end == len(text)
    assert all(b.start < a.end for a, b in zip(chunks, chunks[1:]))  # no gaps


@pytest.mark.parametrize(("size", "overlap"), [(10, 10), (10, 11), (0, 0), (10, -1)])
def test_invalid_settings_rejected(size, overlap):
    with pytest.raises(ValueError):
        chunk_by_char("some text", size, overlap)


def test_sections_for_range_crossing_a_boundary():
    body = "## 1. One\naaaa\n## 2. Two\nbbbb\n"
    sections = parse_sections(body)
    assert [(s.number, s.title) for s in sections] == [(1, "One"), (2, "Two")]
    split = sections[1].start
    assert [s.number for s in sections_for_range(sections, 0, split)] == [1]
    assert [s.number for s in sections_for_range(sections, split - 2, split + 2)] == [1, 2]
    assert [s.number for s in sections_for_range(sections, split, len(body))] == [2]
    assert sections_for_range([Section(1, "t", 10, 20)], 0, 10) == []  # half-open ranges


def test_policy_files_parse_and_chunk():
    settings = get_settings()
    docs = {d.ref: d for d in load_policies(settings.policies_dir)}
    assert set(docs) == {"DEP-OPS v1", "DEP-POLICY v3", "DEP-POLICY v2", "DEP-MANAGER v1"}
    assert docs["DEP-POLICY v2"].status == "ARCHIVED" and docs["DEP-POLICY v2"].effective_to is not None
    assert docs["DEP-MANAGER v1"].allowed_roles == ["manager"]

    chunks = chunk_document(docs["DEP-POLICY v3"], settings.policy_chunk_size, settings.policy_chunk_overlap)
    assert all(len(c.text) <= settings.policy_chunk_size for c in chunks)
    assert any(2 in c.sections and "50,000" in c.text for c in chunks)
    assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_processing_rule_matches_active_policy_text():
    """rules.py hard-codes the threshold; it must agree with DEP-POLICY v3 §2."""
    docs = {d.ref: d for d in load_policies(get_settings().policies_dir)}
    v3 = docs["DEP-POLICY v3"]
    section2 = next(s for s in v3.sections if s.number == 2)
    text = v3.body[section2.start : section2.end]
    amounts = [Decimal(m.replace(",", "")) for m in re.findall(r"(\d{1,3}(?:,\d{3})+)\s*ש״ח", text)]
    assert amounts == [ILS_REVIEW_THRESHOLD]
    assert "ILS" in text and "USD" in text and "ללא המרה" in text
