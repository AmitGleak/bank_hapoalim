"""Policy retrieval against the real Elasticsearch + embedding model (index: policies_test)."""

import pytest

from app.policies.search import search_policies
from tests.conftest import as_user

THRESHOLD_Q = "מהו הסף להעברת הפקדה בשקלים לבדיקה ידנית?"
ROUTING_Q = "מהו קוד הניתוב להעברת הפקדות לצוות הבדיקה?"

pytestmark = pytest.mark.usefixtures("policy_index")


async def test_current_rule_comes_from_the_active_version():
    hits = await search_policies(THRESHOLD_Q, "banker")
    assert hits, "expected at least one relevant chunk"
    assert hits[0].ref == "DEP-POLICY v3" and 2 in hits[0].sections
    assert "50,000" in hits[0].text
    assert all(h.status == "ACTIVE" for h in hits)
    assert not any(h.ref == "DEP-POLICY v2" for h in hits)


async def test_archived_version_only_on_request():
    hits = await search_policies(THRESHOLD_Q, "banker", include_archived=True)
    refs = {h.ref for h in hits}
    assert {"DEP-POLICY v3", "DEP-POLICY v2"} <= refs
    v2 = next(h for h in hits if h.ref == "DEP-POLICY v2")
    assert v2.status == "ARCHIVED" and v2.superseded_by == "DEP-POLICY v3"


async def test_restricted_document_is_filtered_before_retrieval():
    banker_hits = await search_policies(ROUTING_Q, "banker")
    assert not any(h.doc_id == "DEP-MANAGER" for h in banker_hits)
    assert not any("RTG-SOUTH-4471" in h.text for h in banker_hits)

    manager_hits = await search_policies(ROUTING_Q, "manager")
    assert manager_hits[0].doc_id == "DEP-MANAGER"
    assert any("RTG-SOUTH-4471" in h.text for h in manager_hits)


async def test_operational_question():
    hits = await search_policies("מה עושים כשאותה הפקדה מופיעה פעמיים עם סכום שונה?", "banker")
    assert hits[0].ref == "DEP-OPS v1" and 2 in hits[0].sections


async def test_unrelated_question_returns_nothing():
    assert await search_policies("מה מזג האוויר מחר בתל אביב?", "banker") == []


async def test_roles_without_policies_get_nothing():
    assert await search_policies(THRESHOLD_Q, "ops") == []


async def test_search_endpoint_is_role_scoped(client):
    resp = await client.get("/policies/search", params={"q": ROUTING_Q}, headers=as_user("banker"))
    assert resp.status_code == 200
    assert all(h["doc_id"] != "DEP-MANAGER" for h in resp.json()["hits"])
    docs = (await client.get("/policies", headers=as_user("banker"))).json()
    assert {d["ref"] for d in docs} == {"DEP-OPS v1", "DEP-POLICY v3", "DEP-POLICY v2"}
