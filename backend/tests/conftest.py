"""Test setup.

- Uses a separate database `deposit_ops_test` in the compose Postgres, recreated from
  db/init/001_schema.sql at session start (requires `docker compose up -d`).
- Kafka is replaced by FakePublisher: routes publish into a list, and `drain()` feeds the
  captured events through the real consumer handlers, in order. This tests the event
  contract and idempotency without a broker.
- Policy search tests use the real Elasticsearch (index `policies_test`) and the real
  embedding model. The Anthropic API is never called: agent tests use a stub client.
"""

import asyncio
import os
from pathlib import Path
from typing import Any

import asyncpg
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
SAMPLE_XLSX = BACKEND_DIR.parent / "deposits.xlsx"

PG_DSN = os.environ.get("TEST_PG_DSN", "postgresql://deposit_ops:deposit_ops@localhost:5432")
TEST_DB = "deposit_ops_test"

# Must be set before any app module is imported (settings are cached, engine is global).
os.environ["DATABASE_URL"] = f"{PG_DSN.replace('postgresql://', 'postgresql+asyncpg://')}/{TEST_DB}"
os.environ["PROCESSING_DELAY_SECONDS"] = "0"
os.environ["SIMULATED_FAILURE_IDS"] = "D1009"
os.environ["POLICY_INDEX"] = "policies_test"  # never touch the demo index
# Tests must never call the paid API: the agent tests inject a stub client.
os.environ.pop("ANTHROPIC_API_KEY", None)


async def _recreate_test_db() -> None:
    admin = await asyncpg.connect(f"{PG_DSN}/postgres")
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{TEST_DB}"')
    finally:
        await admin.close()
    conn = await asyncpg.connect(f"{PG_DSN}/{TEST_DB}")
    try:
        await conn.execute((BACKEND_DIR / "db" / "init" / "001_schema.sql").read_text(encoding="utf-8"))
    finally:
        await conn.close()


def pytest_sessionstart(session: pytest.Session) -> None:
    asyncio.run(_recreate_test_db())


from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.core.kafka.consumer import dispatch  # noqa: E402
from app.main import EVENT_HANDLERS, app  # noqa: E402


class FakePublisher:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, Any]]] = []
        self.fail = False

    async def publish_many(self, events: list[tuple[str, dict[str, Any]]]) -> None:
        if self.fail:
            raise ConnectionError("broker unavailable")
        self.events.extend(events)


@pytest.fixture
def publisher() -> FakePublisher:
    return FakePublisher()


@pytest.fixture(autouse=True)
async def clean_db():
    async with SessionLocal() as s, s.begin():
        await s.execute(text("TRUNCATE import_batches RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
async def client(publisher: FakePublisher):
    app.state.publisher = publisher  # lifespan (real Kafka) is not run by ASGITransport
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest.fixture
def drain(publisher: FakePublisher):
    """Consume everything published so far through the real handlers. Returns outcomes."""

    async def _drain(*, replay: bool = False) -> list[str]:
        batch = list(publisher.events)
        if not replay:
            publisher.events.clear()
        return [await dispatch(EVENT_HANDLERS, SessionLocal, event) for _key, event in batch]

    return _drain


def as_user(username: str) -> dict[str, str]:
    return {"X-User": username}


async def upload_sample(client: AsyncClient) -> dict:
    resp = await client.post(
        "/imports",
        headers=as_user("ops"),
        files={"file": ("deposits.xlsx", SAMPLE_XLSX.read_bytes())},
    )
    assert resp.status_code == 202, resp.text
    return resp.json()


@pytest.fixture(scope="session")
async def policy_index():
    """Build the `policies_test` index once per run from the real policy files."""
    from app.policies.index import get_es, reindex

    await reindex()
    yield
    await get_es().indices.delete(index="policies_test", ignore_unavailable=True)
