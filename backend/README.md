# Deposit Operations — Backend

The backend for the FDE take-home. It imports deposits from Excel, processes them asynchronously through Kafka against the active deposit policy, and keeps an auditable status history. Every read and write is limited to the caller's branch on the server.

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 (async) + asyncpg · aiokafka · PostgreSQL 16 · Apache Kafka 3.8 (KRaft) · uv · pytest

## Run it

Prerequisites: Docker and [uv](https://docs.astral.sh/uv/).

```powershell
cd backend
Copy-Item .env.example .env      # then set the passwords
docker compose up -d             # postgres + kafka + one-shot topic creation
uv sync
uv run uvicorn app.main:app --port 8000
```

The interactive API docs are at <http://localhost:8000/docs>.

Compose creates the schema and the demo users on the **first** Postgres start (`db/init/001_schema.sql`). To start from scratch, run `docker compose down -v`.

### Load the demo data

```powershell
curl.exe -H "X-User: ops" -F "file=@../deposits.xlsx" http://localhost:8000/imports
```

The response gives a `batch_id`. Then:

```powershell
curl.exe -H "X-User: ops" http://localhost:8000/imports/<batch_id>
curl.exe -X POST -H "X-User: banker" http://localhost:8000/imports/<batch_id>/process
curl.exe -X POST -H "X-User: manager" http://localhost:8000/imports/<batch_id>/process
curl.exe -H "X-User: banker" http://localhost:8000/deposits
```

### Demo identities

Send `X-User: <username>`. The server loads that user's role and branch from the database; the client never states its own branch.

| User | Role | Branch | Can do |
|---|---|---|---|
| `ops` | ops | none | Import files, see import summaries, read all deposits. Cannot process. |
| `banker` | banker | NORTH | Read NORTH deposits, process and retry them |
| `manager` | manager | SOUTH | Read SOUTH deposits, process and retry them |

The uploaded file mixes both branches, so a dedicated operations identity (`ops`) loads it. That's allowed by the brief. In production, `X-User` would be replaced by SSO/JWT validation that produces the same `User` object.

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `deposit_ops` | Used by compose |
| `DATABASE_URL` | `postgresql+asyncpg://deposit_ops:…@localhost:5432/deposit_ops` | App database |
| `KAFKA_BOOTSTRAP` | `localhost:9092` | Kafka broker |
| `KAFKA_TOPIC` | `deposits.events` | Event topic |
| `KAFKA_CONSUMER_GROUP` | `deposit-processor` | Consumer group |
| `SIMULATED_FAILURE_IDS` | *(empty)*; set to `D1009` for the demo | The **PROCESS** attempt for these IDs fails. An explicit **RETRY** then succeeds. |
| `PROCESSING_DELAY_SECONDS` | `1.0` | How long a deposit stays in `PROCESSING` (simulated work) |

`.env` is git-ignored. `.env.example` contains placeholder values only.

## Architecture

```mermaid
flowchart LR
  subgraph API["FastAPI app"]
    IMP["POST /imports<br/>parse + validate"]
    PRC["POST /imports/{id}/process<br/>POST /deposits/{id}/retry"]
    RD["GET /deposits…<br/>branch-scoped reads"]
    CON["Consumer<br/>(same process)"]
  end
  K[("Kafka<br/>deposits.events<br/>key = deposit_id")]
  PG[("PostgreSQL")]

  IMP -- "invalid rows" --> PG
  IMP -- "DEPOSIT_IMPORTED<br/>(per valid row)" --> K
  PRC -- "attempt rows" --> PG
  PRC -- "PROCESS_REQUESTED<br/>(per deposit)" --> K
  K --> CON
  CON -- "dedupe → PENDING<br/>PROCESSING → final" --> PG
  RD --> PG
```

### One topic, two event types

All events go to `deposits.events` and are **keyed by `deposit_id`**. Every event for one deposit therefore lands on the same partition and is consumed in publish order. That's how "first valid row wins" holds across files, and why an import event is always handled before the process request for the same deposit.

| Event | Published by | Consumer does |
|---|---|---|
| `DEPOSIT_IMPORTED` | `POST /imports`, once per **valid** row | Stores the deposit as `PENDING` if the ID is new. Otherwise records the row as `DUPLICATE` (identical values) or `CONFLICT` (different values, with the fields that differ). The original record is never changed. |
| `PROCESS_REQUESTED` | `POST /imports/{batch}/process` or `POST /deposits/{id}/retry`, an explicit banker action | Moves `PENDING`/`FAILED` → `PROCESSING` → `COMPLETED`, `REVIEW_REQUIRED` or `FAILED`, and writes the status history |

The envelope is `{event_id, event_type, schema_version, occurred_at, payload}`. Amounts are sent as strings so they keep their decimal precision.

### Processing rule (DEP-POLICY v3 §2)

An ILS deposit of 50,000 or more → `REVIEW_REQUIRED`. Every other deposit → `COMPLETED`. The rule applies to ILS only: USD is never converted for the threshold. `REVIEW_REQUIRED` is the end of the flow, because the review happens outside the system. Each decision stores `decision_reason` and `policy_ref`. The rule is in `app/processing.py`.

### Idempotency and delivery guarantees

Kafka delivers **at least once**. For every message the consumer commits the database transaction first and the Kafka offset second. If the app crashes in between, the message is delivered again, and the handlers make that harmless:

| Risk | What prevents it |
|---|---|
| A redelivered `DEPOSIT_IMPORTED` | `import_row_results` primary key `(batch_id, row_number)`. A row that already has a result is skipped. |
| The same deposit in two files, or twice in one file | `deposits.deposit_id` primary key, inserted with `ON CONFLICT DO NOTHING`, then compared field by field |
| A double-click or concurrent process/retry requests | Partial unique index: at most one `QUEUED`/`RUNNING` attempt per deposit. The second request queues nothing. |
| A redelivered `PROCESS_REQUESTED` | The attempt row acts as a state machine: `QUEUED` → start, `RUNNING` → resume after a crash, `DONE` → no-op. Status changes take a `SELECT … FOR UPDATE` row lock. |
| Kafka is down when a process request is published | The attempts are closed as `PUBLISH_FAILED`, so they don't block the next click, and the route returns 503 |
| A broken (poison) message | Malformed events are skipped right away. Other errors are retried 5 times with backoff, then skipped (a dead-letter topic in production). |

Producer: `acks=all` and `enable_idempotence=True`, so producer retries can't duplicate messages on the broker.

## Data model

```mermaid
erDiagram
  users ||--o{ import_batches : uploads
  import_batches ||--o{ import_row_results : "row outcomes"
  import_batches ||--o{ deposits : "first imported in"
  deposits ||--o{ processing_attempts : has
  users ||--o{ processing_attempts : requests
  deposits ||--o{ deposit_status_history : has
  processing_attempts |o--o{ deposit_status_history : caused
```

| Table | Key | Notes |
|---|---|---|
| `users` | `id`, unique `username` | `role` is ops, banker or manager. `branch_id` is required for bankers and managers and NULL for ops (enforced by a CHECK). |
| `import_batches` | `id` (uuid) | Who uploaded it, the filename, the number of non-blank rows |
| `import_row_results` | `(batch_id, row_number)` | `ACCEPTED`, `DUPLICATE`, `CONFLICT` or `INVALID`, with a reason |
| `deposits` | `deposit_id` | `amount NUMERIC(14,2)` (exact decimal), status, decision reason, policy reference, the batch and row it first came from |
| `processing_attempts` | `attempt_id` (uuid) | `PROCESS` or `RETRY`; `QUEUED`, `RUNNING` or `DONE`; the result and who requested it. One in-flight attempt per deposit. |
| `deposit_status_history` | `id` | from → to, reason, actor, attempt, timestamp. This is the audit log the brief asks for. |

## API

| Method | Path | Roles | Purpose |
|---|---|---|---|
| POST | `/imports` | ops | Upload an xlsx. Returns `202 {batch_id, total_rows, published, invalid}`. |
| GET | `/imports` | ops | List batches |
| GET | `/imports/{batch_id}` | ops | Batch summary: counts by outcome, `pending`, `complete`, and each row's outcome with its reason |
| POST | `/imports/{batch_id}/process` | banker, manager | Queue the batch's **PENDING deposits in the caller's branch**. Returns `{queued, already_in_flight}`. |
| POST | `/deposits/{id}/retry` | banker, manager | Retry a `FAILED` deposit. Another branch's deposit → 404; any other status, or a retry already in flight → 409. |
| GET | `/deposits?status=&q=&batch_id=&limit=&offset=` | all | Branch-scoped list. `q` searches deposit IDs. `counts_by_status` is the status summary for the user's whole branch. |
| GET | `/deposits/{id}` | all | Details, the processing attempts and `can_retry`. Another branch's deposit → 404, so its ID isn't confirmed to exist. |
| GET | `/deposits/{id}/history` | all | The full status history |
| GET | `/users/me`, `/health` | — | Identity and health checks |

**Branch checks:** every deposits query goes through `scoped()` in `app/routes/deposits.py`, and the process route filters on `Deposit.branch_id == user.branch_id`. Neither ever takes a branch from the request.

**Actions that change data:** `POST /imports` creates a batch and invalid row results, then publishes events. `POST …/process` and `POST …/retry` create attempts, then publish. The consumer writes deposits, row results, status changes and history.

## Tests

```powershell
docker compose up -d
uv run pytest
```

The tests use a separate database, `deposit_ops_test`, recreated from the schema file on every run. Kafka is replaced by an in-memory publisher whose events are fed through the **real consumer handlers**, so the event contract and the idempotency logic are tested without a broker.

| Evidence the brief asks for | Test |
|---|---|
| A bad row, with its row number and reason | `test_ingest.py::test_sample_file_rows`, `test_invalid_values`, `test_flow.py::test_import_summary_with_row_reasons` |
| Re-import keeps the deposit count | `test_reimport_keeps_deposit_count` |
| Redelivered or replayed events | `test_redelivered_import_events_have_no_effect`, `test_replayed_process_events_have_no_effect` |
| A double-click | `test_double_click_queues_one_attempt` |
| Branch permissions | `test_reads_are_branch_scoped`, `test_processing_applies_rule_within_branch`, `test_retry_rejections` |
| The amount rule (50,000 inclusive, USD not converted) | `test_processing.py`, `test_processing_applies_rule_within_branch` |
| A retry after a recoverable failure | `test_failed_deposit_can_be_retried` |

The same scenarios were also checked manually against the real Kafka broker: a double-click with two simultaneous requests, and rewinding the consumer group to offset 0 to replay every event. All replayed events were reported as `REDELIVERY`, and the history, attempts and deposit statuses were unchanged.

## Design decisions and known limitations

- **Validation happens in the import route.** Invalid rows are recorded right away and never published. Duplicates and conflicts are detected by the consumer, because that depends on what is already stored. The batch summary is therefore complete only once `pending == 0`.
- **The import route writes to the database and then to Kafka, without a shared transaction.** If Kafka fails after the batch is committed, the route returns 503 and that batch's valid rows stay `pending`. The production fix is a transactional **outbox** table plus a relay process.
- **Processing runs in two transactions**, so `PROCESSING` is visible while the simulated work runs. A crash between them leaves the attempt `RUNNING`, and redelivery resumes it.
- **The consumer runs inside the API process** (FastAPI lifespan) and handles messages one at a time, so the simulated delay holds up the messages behind it. To scale, run more consumers in the same group (up to the number of partitions) or move the consumer into its own process. The handlers are already safe to run concurrently.
- **The rule constants are hard-coded** in `app/processing.py` and must match `policies/DEP-POLICY v3`, which is written in a later step.
- **No database migration tool.** Compose applies the SQL file once, on first start. A real project would use Alembic.
