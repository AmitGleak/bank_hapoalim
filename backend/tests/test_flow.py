"""End-to-end flow through the API and the consumer handlers, against a real Postgres.

Kafka is replaced by FakePublisher + drain() (see conftest.py).
"""

import pytest
from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.deposits.models import Deposit, DepositStatusHistory
from app.processing.models import ProcessingAttempt
from tests.conftest import as_user, upload_sample


async def count(model) -> int:
    async with SessionLocal() as s:
        return await s.scalar(select(func.count()).select_from(model))


async def statuses(client, user: str) -> dict[str, str]:
    resp = await client.get("/deposits", headers=as_user(user))
    assert resp.status_code == 200
    return {d["deposit_id"]: d["status"] for d in resp.json()["items"]}


async def imported(client, drain) -> str:
    batch_id = (await upload_sample(client))["batch_id"]
    await drain()
    return batch_id


# --- authentication / roles -------------------------------------------------------


async def test_identity_required(client):
    assert (await client.get("/deposits")).status_code == 401
    assert (await client.get("/deposits", headers=as_user("mallory"))).status_code == 401


async def test_only_ops_can_import(client):
    for user in ("banker", "manager"):
        resp = await client.post("/imports", headers=as_user(user), files={"file": ("x.xlsx", b"")})
        assert resp.status_code == 403


async def test_ops_cannot_process(client, drain):
    batch_id = await imported(client, drain)
    assert (await client.post(f"/imports/{batch_id}/process", headers=as_user("ops"))).status_code == 403


# --- import -----------------------------------------------------------------------


async def test_import_summary_with_row_reasons(client, publisher, drain):
    accepted = await upload_sample(client)
    assert accepted["total_rows"] == 13 and accepted["published"] == 9 and accepted["invalid"] == 4
    assert all(key == event["payload"]["deposit_id"] for key, event in publisher.events)  # keyed by deposit_id

    pending = (await client.get(f"/imports/{accepted['batch_id']}", headers=as_user("ops"))).json()
    assert pending["pending"] == 9 and not pending["complete"]

    await drain()
    summary = (await client.get(f"/imports/{accepted['batch_id']}", headers=as_user("ops"))).json()
    assert (summary["accepted"], summary["duplicates"], summary["conflicts"], summary["invalid"]) == (7, 1, 1, 4)
    assert summary["complete"]
    rows = {r["row_number"]: r for r in summary["rows"]}
    assert rows[8]["outcome"] == "DUPLICATE"
    assert rows[9]["outcome"] == "CONFLICT" and "amount במקור 1200.00, בשורה זו 1250.00" in rows[9]["reason"]
    assert rows[6]["outcome"] == "INVALID" and "חיובי" in rows[6]["reason"]


async def test_batch_list(client, drain):
    await imported(client, drain)
    second = await upload_sample(client)
    batches = (await client.get("/imports", headers=as_user("ops"))).json()
    assert [b["batch_id"] for b in batches][0] == second["batch_id"]  # newest first
    assert {k: batches[0][k] for k in ("filename", "uploaded_by", "total_rows", "invalid")} == {
        "filename": "deposits.xlsx",
        "uploaded_by": "ops",
        "total_rows": 13,
        "invalid": 4,
    }
    assert batches[0]["created_at"]
    assert (await client.get("/imports", headers=as_user("banker"))).status_code == 403


async def test_bad_file_rejected(client):
    resp = await client.post("/imports", headers=as_user("ops"), files={"file": ("x.xlsx", b"nope")})
    assert resp.status_code == 422


async def test_reimport_keeps_deposit_count(client, drain):
    await imported(client, drain)
    second = await upload_sample(client)
    await drain()
    assert await count(Deposit) == 7
    summary = (await client.get(f"/imports/{second['batch_id']}", headers=as_user("ops"))).json()
    assert (summary["accepted"], summary["duplicates"], summary["conflicts"]) == (0, 8, 1)


async def test_redelivered_import_events_have_no_effect(client, drain):
    await upload_sample(client)
    first = await drain(replay=True)
    again = await drain()
    assert "ACCEPTED" in first
    assert set(again) == {"REDELIVERY"}
    assert await count(Deposit) == 7
    assert await count(DepositStatusHistory) == 7


# --- branch scope -----------------------------------------------------------------


async def test_reads_are_branch_scoped(client, drain):
    await imported(client, drain)
    assert set(await statuses(client, "banker")) == {"D1001", "D1002", "D1004", "D1009"}
    assert set(await statuses(client, "manager")) == {"D1003", "D1007", "D1008"}
    assert len(await statuses(client, "ops")) == 7
    for path in ("/deposits/D1003", "/deposits/D1003/history"):
        assert (await client.get(path, headers=as_user("banker"))).status_code == 404
    assert (await client.get("/deposits/D1003", headers=as_user("manager"))).status_code == 200


async def test_list_filters(client, drain):
    await imported(client, drain)
    body = (await client.get("/deposits?q=1002", headers=as_user("banker"))).json()
    assert [d["deposit_id"] for d in body["items"]] == ["D1002"]
    assert body["counts_by_status"]["PENDING"] == 4  # summary covers the whole branch
    assert (await client.get("/deposits?q=%25", headers=as_user("banker"))).json()["total"] == 0
    assert (await client.get("/deposits?status=BOGUS", headers=as_user("banker"))).status_code == 422


# --- processing -------------------------------------------------------------------


async def test_processing_applies_rule_within_branch(client, drain):
    batch_id = await imported(client, drain)
    resp = await client.post(f"/imports/{batch_id}/process", headers=as_user("banker"))
    assert resp.status_code == 202
    assert resp.json()["queued"] == ["D1001", "D1002", "D1004", "D1009"]
    await drain()

    assert await statuses(client, "banker") == {
        "D1001": "COMPLETED",
        "D1002": "REVIEW_REQUIRED",  # exactly 50,000 ILS
        "D1004": "REVIEW_REQUIRED",
        "D1009": "FAILED",  # simulated failure
    }
    assert set((await statuses(client, "manager")).values()) == {"PENDING"}  # other branch untouched

    await client.post(f"/imports/{batch_id}/process", headers=as_user("manager"))
    await drain()
    assert await statuses(client, "manager") == {"D1003": "COMPLETED", "D1007": "COMPLETED", "D1008": "COMPLETED"}

    detail = (await client.get("/deposits/D1002", headers=as_user("banker"))).json()
    assert detail["policy_ref"] == "DEP-POLICY v3 §2"
    history = (await client.get("/deposits/D1002/history", headers=as_user("banker"))).json()
    assert [(h["from_status"], h["to_status"]) for h in history] == [
        (None, "PENDING"),
        ("PENDING", "PROCESSING"),
        ("PROCESSING", "REVIEW_REQUIRED"),
    ]


async def test_double_click_queues_one_attempt(client, publisher, drain):
    batch_id = await imported(client, drain)
    first = (await client.post(f"/imports/{batch_id}/process", headers=as_user("banker"))).json()
    second = (await client.post(f"/imports/{batch_id}/process", headers=as_user("banker"))).json()
    assert len(first["queued"]) == 4
    assert second["queued"] == [] and sorted(second["already_in_flight"]) == sorted(first["queued"])
    assert len(publisher.events) == 4
    await drain()
    assert await count(ProcessingAttempt) == 4
    third = (await client.post(f"/imports/{batch_id}/process", headers=as_user("banker"))).json()
    assert third["queued"] == [] and third["already_in_flight"] == []  # nothing PENDING anymore


async def test_replayed_process_events_have_no_effect(client, drain):
    batch_id = await imported(client, drain)
    await client.post(f"/imports/{batch_id}/process", headers=as_user("banker"))
    await drain(replay=True)
    history_before = await count(DepositStatusHistory)
    before = await statuses(client, "banker")

    assert set(await drain()) == {"REDELIVERY"}
    assert await count(DepositStatusHistory) == history_before
    assert await statuses(client, "banker") == before


async def test_failed_deposit_can_be_retried(client, drain):
    batch_id = await imported(client, drain)
    await client.post(f"/imports/{batch_id}/process", headers=as_user("banker"))
    await drain()
    detail = (await client.get("/deposits/D1009", headers=as_user("banker"))).json()
    assert detail["status"] == "FAILED" and detail["can_retry"]

    assert (await client.post("/deposits/D1009/retry", headers=as_user("banker"))).status_code == 202
    assert (await client.post("/deposits/D1009/retry", headers=as_user("banker"))).status_code == 409  # in flight
    await drain()

    detail = (await client.get("/deposits/D1009", headers=as_user("banker"))).json()
    assert detail["status"] == "COMPLETED" and not detail["can_retry"]
    assert [(a["kind"], a["result"]) for a in detail["attempts"]] == [("PROCESS", "FAILED"), ("RETRY", "COMPLETED")]


@pytest.mark.parametrize(
    ("user", "deposit_id", "code"),
    [
        ("banker", "D1003", 404),  # other branch
        ("banker", "D1001", 409),  # not FAILED
        ("banker", "NOPE", 404),
        ("ops", "D1009", 403),
    ],
)
async def test_retry_rejections(client, drain, user, deposit_id, code):
    batch_id = await imported(client, drain)
    await client.post(f"/imports/{batch_id}/process", headers=as_user("banker"))
    await drain()
    assert (await client.post(f"/deposits/{deposit_id}/retry", headers=as_user(user))).status_code == code


async def test_publish_failure_does_not_block_later_requests(client, publisher, drain):
    batch_id = await imported(client, drain)
    publisher.fail = True
    assert (await client.post(f"/imports/{batch_id}/process", headers=as_user("banker"))).status_code == 503
    publisher.fail = False
    resp = await client.post(f"/imports/{batch_id}/process", headers=as_user("banker"))
    assert len(resp.json()["queued"]) == 4
