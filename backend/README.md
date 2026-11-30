# Deposit Operations — Backend

The backend for the FDE take-home. It imports deposits from Excel, processes them asynchronously through Kafka against the active deposit policy, and keeps an auditable status history. It also indexes the bank's (mock) Hebrew policies in Elasticsearch and runs a read-only banker assistant: Claude Haiku 5.5 with two tools, `get_deposit` and `search_policies`. Every read and write is limited to the caller's branch and role on the server.

**Stack:** Python 3.12 · FastAPI · SQLAlchemy 2 (async) + asyncpg · aiokafka · PostgreSQL 16 · Apache Kafka 3.8 (KRaft) · Elasticsearch 9.5 · sentence-transformers + PyTorch 2.15 (CUDA 13.2) · Anthropic Python SDK (tool runner) · uv · pytest

## Running the application

All commands are for **Windows PowerShell** and assume you start at the repository root.

### 1. Prerequisites

| Tool | Why | Check |
|---|---|---|
| [Docker Desktop](https://www.docker.com/products/docker-desktop/), **running** | Runs PostgreSQL, Kafka and Elasticsearch | `docker compose version` |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Installs Python 3.12 and the dependencies. No separate Python install is needed. | `uv --version` |

| NVIDIA GPU + driver (optional) | Computes the policy embeddings on the GPU. Without one, the same build runs on the CPU, just slower to start. | `nvidia-smi` |
| An Anthropic API key | Only for the assistant. Everything else works without it. | — |

Ports **5432** (Postgres), **9092** (Kafka), **9200** (Elasticsearch) and **8000** (API) must be free. Docker needs about 2 GB of free memory for Elasticsearch.

### 2. Go to the backend folder and check `.env`

```powershell
cd backend
```

`backend/.env` is the single configuration file. Docker Compose and the application both read it. It is committed with local demo values, so you don't need to change anything to run the demo. The variables are described [below](#environment-variables).

### 3. Start PostgreSQL, Kafka and Elasticsearch

```powershell
docker compose up -d
```

This starts four services from `docker-compose.yml`:

| Service | What it does |
|---|---|
| `postgres` | PostgreSQL 16. On its **first** start it runs `db/init/001_schema.sql`, which creates the tables and the 3 demo users. Data is kept in the `pgdata` volume. |
| `kafka` | Single-node Apache Kafka 3.8 in KRaft mode (no ZooKeeper), reachable from your machine at `localhost:9092` |
| `kafka-init` | A one-shot job that waits for Kafka to be healthy, creates the `deposits.events` topic (3 partitions) and exits |
| `elasticsearch` | Single-node Elasticsearch 9.5.7, security disabled for local use only, bound to `127.0.0.1:9200`. Holds the policy index. Data is kept in the `esdata` volume. |

The first run downloads the images (Elasticsearch is about 1.5 GB), which takes a few minutes.

### 4. Check the infrastructure is ready

```powershell
docker compose ps -a
```

Wait until `postgres`, `kafka` and `elasticsearch` show **`(healthy)`** and `kafka-init` shows **`Exited (0)`**. Then confirm the topic, the demo users and Elasticsearch:

```powershell
docker compose logs kafka-init
```

```powershell
docker compose exec postgres psql -U deposit_ops -d deposit_ops -c "select * from users"
```

```powershell
Invoke-RestMethod http://localhost:9200
```

The first command should show `Created topic deposits.events.` and partitions 0–2. The warning about periods and underscores in topic names is harmless. The second should list `ops`, `banker` (NORTH) and `manager` (SOUTH). The third should show `"number": "9.5.7"`.

### 5. Install the dependencies, index the policies and start the API

```powershell
uv sync
```

The first `uv sync` downloads PyTorch with CUDA 13.2 from the PyTorch index (several GB). It runs on the CPU when there is no NVIDIA GPU.

Index the policy documents from `../policies/` into Elasticsearch. The first run downloads the embedding model (about 470 MB). Re-run it whenever a policy file or the chunk settings in `.env` change.

```powershell
uv run python -m app.policies.index
```

It prints the number of chunks per document, for example `DEP-POLICY v3: 4 chunks`.

**For the assistant only:** set your Anthropic API key **in this window**. It is read from the environment and is never written to `.env` or any other file in the repository.

```powershell
$env:ANTHROPIC_API_KEY = "<your key>"
```

Start the API:

```powershell
uv run uvicorn app.main:app --port 8000
```

Leave this window open. The API runs in the foreground, and the consumer runs inside it. The log should show `Embedding model … on cuda` (or `cpu`), `Policy index ready: N chunks`, `Consumer started` and `Application startup complete`. The interactive API docs are at <http://localhost:8000/docs>.

### 6. Walk through the demo

Open a **second** PowerShell window in `backend/` and paste these blocks in order. Each request says who is calling with the `X-User` header.

```powershell
$api = "http://localhost:8000"
$ops = @{ "X-User" = "ops" }; $banker = @{ "X-User" = "banker" }; $manager = @{ "X-User" = "manager" }
```

**Import the sample file as `ops`.** Windows PowerShell 5.1 has no multipart upload, so the upload uses `curl.exe`, which ships with Windows:

```powershell
$batch = (curl.exe -s -H "X-User: ops" -F "file=@../deposits.xlsx" "$api/imports" | ConvertFrom-Json).batch_id
$batch
```

**Check the import summary.** `complete` turns `True` once the consumer has handled every row, usually within a second:

```powershell
Invoke-RestMethod "$api/imports/$batch" -Headers $ops | Format-List accepted, duplicates, conflicts, invalid, pending, complete
(Invoke-RestMethod "$api/imports/$batch" -Headers $ops).rows | Format-Table row_number, deposit_id, outcome, reason -Wrap
```

You should see 7 accepted, 1 duplicate (row 8), 1 conflict (row 9) and 4 invalid (rows 6, 7, 13, 14), each with a reason.

**Process NORTH as `banker`.** Only the banker's own branch is queued:

```powershell
Invoke-RestMethod "$api/imports/$batch/process" -Method Post -Headers $banker
```

Each deposit spends about 1 second in `PROCESSING`. Wait a few seconds, then check:

```powershell
(Invoke-RestMethod "$api/deposits" -Headers $banker).items | Format-Table deposit_id, currency, amount, status, decision_reason -Wrap
```

Expected:
- D1001 `COMPLETED`
- D1002 and D1004 `REVIEW_REQUIRED` (ILS ≥ 50,000)
- D1009 `FAILED` (the simulated failure)

**Retry the failed deposit, then view its history:**

```powershell
Invoke-RestMethod "$api/deposits/D1009/retry" -Method Post -Headers $banker
```

```powershell
Invoke-RestMethod "$api/deposits/D1009/history" -Headers $banker | Format-Table from_status, to_status, actor, reason -Wrap
```

The history should end with `FAILED → PROCESSING → COMPLETED`.

**Branch isolation.** The banker cannot see a SOUTH deposit:

```powershell
Invoke-RestMethod "$api/deposits/D1003" -Headers $banker
```

This fails with **404 Not Found**. The SOUTH deposits are still `PENDING` until `manager` processes them:

```powershell
Invoke-RestMethod "$api/imports/$batch/process" -Method Post -Headers $manager
```

```powershell
(Invoke-RestMethod "$api/deposits" -Headers $manager).items | Format-Table deposit_id, currency, amount, status
```

D1003, D1007 and D1008 should all be `COMPLETED`: 49,999.99 ILS is below the threshold, and USD is never converted.

**Re-import keeps the count.** Importing the same file again gives 0 accepted, 8 duplicates and 1 conflict, and `ops` still sees 7 deposits:

```powershell
$batch2 = (curl.exe -s -H "X-User: ops" -F "file=@../deposits.xlsx" "$api/imports" | ConvertFrom-Json).batch_id
```

```powershell
Invoke-RestMethod "$api/imports/$batch2" -Headers $ops | Format-List accepted, duplicates, conflicts, invalid
(Invoke-RestMethod "$api/deposits" -Headers $ops).total
```

**Policy retrieval (no API key needed).** This is exactly what the agent's `search_policies` tool receives. The banker never gets the manager-only document; the manager does:

```powershell
$q = [uri]::EscapeDataString("מהו קוד הניתוב להעברת הפקדות לצוות הבדיקה?")
(Invoke-RestMethod "$api/policies/search?q=$q" -Headers $banker).hits | Format-Table ref, sections, score
(Invoke-RestMethod "$api/policies/search?q=$q" -Headers $manager).hits | Format-Table ref, sections, score
```

**The assistant (needs `ANTHROPIC_API_KEY` in the API's window, see step 5).** Ask why D1002 was sent to review. The trace shows both tools, and the answer cites `DEP-POLICY v3 §2`:

```powershell
$body = @{ question = "למה D1002 הועברה לבדיקה?"; deposit_id = "D1002" } | ConvertTo-Json
$r = Invoke-RestMethod "$api/assistant/ask" -Method Post -Headers $banker -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body))
$r.answer; $r.citations | Format-Table label, status; $r.trace | Format-Table tool, ok, summary
```

To run the full assistant evaluation (9 scenarios, real Claude calls, a few cents), with the key set in the same window:

```powershell
uv run python -m app.assistant.evaluate
```

It writes `../docs/assistant-evaluation.md` with the expected behaviour, the actual answers, citations, tool traces and automatic checks for each scenario.

### 7. Run the tests

The infrastructure from step 3 must be running, including Elasticsearch. The API doesn't need to be, and no API key is needed.

```powershell
uv run pytest
```

The tests create and use a separate `deposit_ops_test` database and a `policies_test` index, so your demo data is untouched. The agent tests use a scripted stand-in for the model, so they never call the paid API.

### 8. Stop or reset

Stop the API with `Ctrl+C` in its window. Then stop the containers and **keep** the data:

```powershell
docker compose down
```

Or stop them and **wipe** everything: the database, the Kafka topic and consumer offsets, and the policy index. The next `docker compose up -d` re-runs the schema and the seed users; then run `uv run python -m app.policies.index` again.

```powershell
docker compose down -v
```

### Troubleshooting

| Symptom | Fix |
|---|---|
| `port is already allocated` on `docker compose up`, or uvicorn reports `address already in use` | Another process holds 5432, 9092 or 8000. Stop it, or start the API with a different `--port`. |
| The API fails at startup with a Kafka connection error | Kafka was not healthy yet. Wait for `(healthy)` in `docker compose ps -a`, then start the API again. |
| Changes to `db/init/001_schema.sql` have no effect | The schema runs only on the first start of an empty volume. Run `docker compose down -v`, then `docker compose up -d`. |
| `password authentication failed` | The `pgdata` volume was created with different credentials. Run `docker compose down -v`. |
| `docker compose exec kafka /opt/kafka/...` fails in **Git Bash** with a `C:/Program Files/Git/opt/...` path | Git Bash rewrites the path. Use PowerShell, or prefix the command with `MSYS_NO_PATHCONV=1`. |
| The API log says `Policy index is missing or empty` | Run `uv run python -m app.policies.index` (after a wipe, or the first time). |
| The assistant answers `503 העוזר אינו מוגדר` | The API process has no `ANTHROPIC_API_KEY`. Set it in the window that starts the API, then restart the API. |
| The log says `Embedding model … on cpu` although you have an NVIDIA GPU | Update the NVIDIA driver; the PyTorch build needs CUDA 13.2 or newer (`nvidia-smi` shows the supported version). |
| Elasticsearch exits right after starting | Docker has too little memory. Give Docker Desktop at least 4 GB, or lower `ES_JAVA_OPTS` in `docker-compose.yml`. |

### Demo identities

Send `X-User: <username>`. The server loads that user's role and branch from the database; the client never states its own branch.

| User | Role | Branch | Can do |
|---|---|---|---|
| `ops` | ops | none | Import files, see import summaries, read all deposits. Cannot process. |
| `banker` | banker | NORTH | Read NORTH deposits, process and retry them |
| `manager` | manager | SOUTH | Read SOUTH deposits, process and retry them |

The uploaded file mixes both branches, so a dedicated operations identity (`ops`) loads it. That's allowed by the brief. In production, `X-User` would be replaced by SSO/JWT validation that produces the same `User` object.

### Environment variables

All variables live in `backend/.env`, which Docker Compose and the application both read.

| Variable | Value in `.env` | Used by | Purpose |
|---|---|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `deposit_ops` | compose | Credentials and database name for the Postgres container |
| `DATABASE_URL` | `postgresql+asyncpg://deposit_ops:deposit_ops@localhost:5432/deposit_ops` | app | App database connection |
| `KAFKA_BOOTSTRAP` | `localhost:9092` | app | Kafka broker |
| `KAFKA_TOPIC` | `deposits.events` | app, compose | Event topic (created by `kafka-init`) |
| `KAFKA_CONSUMER_GROUP` | `deposit-processor` | app | Consumer group |
| `SIMULATED_FAILURE_IDS` | `D1009` | app | The **PROCESS** attempt for these IDs fails. An explicit **RETRY** then succeeds. Leave it empty to turn the simulation off. |
| `PROCESSING_DELAY_SECONDS` | `1.0` | app | How long a deposit stays in `PROCESSING` (simulated work) |
| `ELASTICSEARCH_URL` | `http://localhost:9200` | app | Elasticsearch |
| `POLICY_INDEX` | `policies` | app | Index holding the policy chunks |
| `EMBEDDING_MODEL` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | app | Hebrew-capable embedding model (384 dimensions) |
| `POLICY_CHUNK_SIZE` / `POLICY_CHUNK_OVERLAP` | `400` / `60` | app | Characters per chunk and characters shared by consecutive chunks. Re-run the index command after changing them. |
| `POLICY_SEARCH_K` | `4` | app | Chunks returned per search |
| `POLICY_MIN_SIMILARITY` | `0.35` | app | Minimum cosine similarity for a chunk to count as relevant |
| `ANTHROPIC_MODEL` | `claude-haiku-5-5` | app | Model behind the assistant |
| `ASSISTANT_MAX_ITERATIONS` / `ASSISTANT_MAX_TOKENS` | `6` / `4000` | app | Upper bounds for one assistant answer: model turns, and output tokens per turn |

**Secrets never go in `.env`.** The file is committed and contains local demo values only. The `ANTHROPIC_API_KEY` the assistant needs is read from the process environment only; set it in the window that starts the API:

```powershell
$env:ANTHROPIC_API_KEY = "<your key>"
```

Environment variables always override values from `.env`.

## Project structure

```
backend/
  docker-compose.yml        postgres, kafka, kafka-init, elasticsearch
  .env                      the single config file (local demo values, no secrets)
  db/init/001_schema.sql    tables, constraints, indexes, demo users
  app/
    main.py                 creates the app, includes routers, starts the producer and consumer, maps event types to handlers
    core/                   shared infrastructure
      config.py             settings (environment variables, then .env)
      database.py           engine, session factory, SessionDep, declarative Base
      events.py             event envelope and event-type constants
      kafka/producer.py     EventPublisher (acks=all, idempotent)
      kafka/consumer.py     consumer loop + dispatch(event_type -> handler)
    users/                  models.py · schemas.py · dependencies.py (auth) · router.py
    imports/                models.py · schemas.py · parser.py (xlsx validation) · events.py · service.py · handlers.py · router.py
    deposits/               models.py · schemas.py · service.py (branch-scoped queries) · router.py
    processing/             models.py · schemas.py · rules.py (policy rule) · events.py · service.py · handlers.py · router.py
    policies/               chunking.py · documents.py · embeddings.py · index.py (index + CLI) · search.py · schemas.py · router.py
    assistant/              prompts.py · tools.py · citations.py · agent.py · schemas.py · router.py · evaluate.py (live evaluation)
  tests/
../policies/                the four Hebrew policy documents (Markdown + YAML front matter)
```

Each entity module follows the same convention:

| File | Contains |
|---|---|
| `models.py` | SQLAlchemy ORM tables (they mirror `001_schema.sql`) |
| `schemas.py` | Pydantic request and response models |
| `router.py` | FastAPI endpoints only. They check roles, call the service and map errors to HTTP codes. |
| `service.py` | Business logic and queries |
| `events.py` | Builders for the events this module publishes |
| `handlers.py` | Consumer handlers for the events this module owns |

**Dependency rule:** `core` never imports from an entity module. The consumer receives its `event_type → handler` map from `main.py`, so core doesn't need to know about imports or processing. Entity modules may use each other's models and services; for example, `processing` reads `deposits.models`, and `deposits` reads `processing.models` to list attempts.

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

An ILS deposit of 50,000 or more → `REVIEW_REQUIRED`. Every other deposit → `COMPLETED`. The rule applies to ILS only: USD is never converted for the threshold. `REVIEW_REQUIRED` is the end of the flow, because the review happens outside the system. Each decision stores `decision_reason` and `policy_ref`. The rule is in `app/processing/rules.py`.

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

### Policies and retrieval (RAG)

```mermaid
flowchart LR
  MD["policies/*.md<br/>front matter + numbered sections"] --> CH["chunk_by_char<br/>400 chars, 60 overlap"]
  CH --> EMB["multilingual MiniLM<br/>384-dim, CUDA"]
  EMB --> ES[("Elasticsearch<br/>policies index")]
  Q["question + user role"] --> S["search_policies"]
  S -- "kNN (cosine ≥ 0.35) + BM25<br/>filter: role, active, effective today" --> ES
  ES -- "permitted chunks only" --> S
```

- **Documents.** Four Hebrew Markdown files in `policies/`. Their YAML front matter holds the ID, version, status (`ACTIVE` or `ARCHIVED`), allowed roles and effective dates:

  | Document | Who may read it | Status |
  |---|---|---|
  | `DEP-OPS v1` | banker, manager | active |
  | `DEP-POLICY v3` | banker, manager | active from 2026-11-01; §2 sets the 50,000 ILS threshold |
  | `DEP-POLICY v2` | banker, manager | archived; old 75,000 threshold |
  | `DEP-MANAGER v1` | manager only | active; holds a synthetic routing code |

- **Chunking.** `chunk_by_char` splits each document body into fixed character windows with overlap (`POLICY_CHUNK_SIZE` / `POLICY_CHUNK_OVERLAP`); it does not split on Markdown headings. The `## N.` headings are used only to label which section(s) each chunk overlaps, so an answer can cite `DEP-POLICY v3 §2`. 400 characters keeps a Hebrew chunk within the model's 128-token input limit, so nothing is silently truncated when it's embedded.
- **Embeddings.** `paraphrase-multilingual-MiniLM-L12-v2` via sentence-transformers. It's loaded once and moved to CUDA when `torch.cuda.is_available()`, otherwise it runs on the CPU. It's the multilingual sibling of `all-MiniLM-L6-v2` (same 384 dimensions and code), chosen because the policies are Hebrew and questions may be Hebrew or English.
- **Index.** A `dense_vector` (cosine, `int8_hnsw`) plus keyword metadata. `uv run python -m app.policies.index` rebuilds the index with stable chunk IDs, so re-running gives the same result.
- **Permissions before the model.** The role filter (`allowed_roles`) is part of the Elasticsearch query, applied both to the kNN candidates and to the final results. Text a user may not read is never returned to the API, let alone sent to the LLM.
- **Active version first.** By default the query also requires `status = ACTIVE` and an effective period that covers today, so "what is the current threshold" can only come from v3. Archived versions are searched only with `include_archived=true`, which the agent uses for history questions.
- **Hybrid relevance.** A kNN query with a minimum cosine similarity is **required**; a BM25 match on the same text only adds to the score. Clearly unrelated questions return nothing, which leads to "not in the policies". Near-misses (a deposit-related question that no policy answers) can still return a passage, so the agent is instructed to say the information isn't available when the passages don't answer the question.

### Assistant (agent with tool calling)

- **Loop.** Claude **Haiku 5.5** through the Anthropic Python SDK's tool runner (`AsyncAnthropic().beta.messages.tool_runner`), with adaptive thinking at `medium` effort and at most `ASSISTANT_MAX_ITERATIONS` model turns. It runs inside this API, not as a hosted agent, because the tools must execute with the caller's server-side identity and database session.
- **Tools.** There are two, both read-only, with schemas generated from typed Python signatures. They're built per request as closures over the authenticated user, so permissions always come from the server:

  | Tool | Returns |
  |---|---|
  | `get_deposit(deposit_id)` | Status, amount, currency, decision reason, policy reference and recent history. Uses the same branch-scoped lookup as the deposits API; another branch's deposit is reported as not found. |
  | `search_policies(query, include_archived=false)` | The permitted chunks with document, version, status and sections |

- **No write tools.** The agent can't process, retry or change anything, and its prompt tells it to point the banker to the explicit Process / Retry actions.
- **Prompt.** The system prompt is static. Today's date, the user's role and branch, and the selected deposit go in the user message. The prompt requires:
  - Hebrew answers;
  - a `[DOC vN §S]` citation for every policy statement;
  - "not available in the policies" when nothing relevant is found;
  - asking for the deposit ID when it's missing;
  - never guessing a deposit's state.
- **Verified citations.** Citations are parsed from the answer and kept only if a chunk of that document, version and section was actually returned to the model in this request. Others are reported as `dropped_citations` and never shown as sources.
- **Trace.** Each tool call is recorded (tool, input, ok, summary, duration) and returned with the answer, so the UI can show what the agent did.
- **API key.** `ANTHROPIC_API_KEY` is read from the environment only. Without it, `/assistant/ask` returns 503 with a Hebrew message; nothing else is affected.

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
| GET | `/imports` | ops | List batches, newest first: file, uploader, time, rows, invalid rows |
| GET | `/imports/{batch_id}` | ops | Batch summary: counts by outcome, `pending`, `complete`, and each row's outcome with its reason |
| POST | `/imports/{batch_id}/process` | banker, manager | Queue the batch's **PENDING deposits in the caller's branch**. Returns `{queued, already_in_flight}`. |
| POST | `/deposits/{id}/retry` | banker, manager | Retry a `FAILED` deposit. Another branch's deposit → 404; any other status, or a retry already in flight → 409. |
| GET | `/deposits?status=&q=&batch_id=&limit=&offset=` | all | Branch-scoped list. `q` searches deposit IDs. `counts_by_status` is the status summary for the user's whole branch. |
| GET | `/deposits/{id}` | all | Details, the processing attempts and `can_retry`. Another branch's deposit → 404, so its ID isn't confirmed to exist. |
| GET | `/deposits/{id}/history` | all | The full status history |
| GET | `/policies` | all | The policy documents the caller's role may read (all versions) |
| GET | `/policies/search?q=&include_archived=` | all | Raw retrieval with the caller's role filter: the chunks the agent's `search_policies` tool would receive |
| POST | `/assistant/ask` | all | `{question, deposit_id?, history?}` → `{answer, citations, dropped_citations, trace, model, stop_reason, iterations, usage}`. Read-only; tools use the caller's permissions. |
| GET | `/users/me`, `/health` | — | Identity and health checks |

**Branch checks:** every deposits query goes through `scoped()` and `get_scoped_deposit()` in `app/deposits/service.py`, and the process route (`pending_in_branch()` in `app/processing/service.py`) filters on `Deposit.branch_id == user.branch_id`. Neither ever takes a branch from the request.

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
| Chunking (window size, overlap, section labels) | `test_chunking.py` |
| The processing rule matches the active policy text | `test_chunking.py::test_processing_rule_matches_active_policy_text` |
| The active version is used; archived only on request | `test_policy_search.py::test_current_rule_comes_from_the_active_version`, `test_archived_version_only_on_request` |
| A restricted document never reaches a banker | `test_policy_search.py::test_restricted_document_is_filtered_before_retrieval`, `test_assistant.py::test_restricted_policy_never_reaches_the_banker` |
| No answer in the policies | `test_policy_search.py::test_unrelated_question_returns_nothing` |
| The agent uses both tools, and only verified citations are shown | `test_assistant.py::test_combined_question_uses_both_tools_and_verified_citations` |
| The agent can't read another branch's deposit | `test_assistant.py::test_other_branch_deposit_is_not_found` |
| The agent is read-only | `test_assistant.py::test_tools_are_read_only` |

The search tests run against the real Elasticsearch and embedding model. The agent tests replace the model with a scripted runner that calls the real tools, so permissions, the trace, citation checks and refusal handling are all exercised without paid API calls. The live behaviour of Haiku itself is covered by `uv run python -m app.assistant.evaluate` (see the demo walkthrough), which needs an API key.

The same scenarios were also checked manually against the real Kafka broker: a double-click with two simultaneous requests, and rewinding the consumer group to offset 0 to replay every event. All replayed events were reported as `REDELIVERY`, and the history, attempts and deposit statuses were unchanged.

## Design decisions and known limitations

- **Validation happens in the import route.** Invalid rows are recorded right away and never published. Duplicates and conflicts are detected by the consumer, because that depends on what is already stored. The batch summary is therefore complete only once `pending == 0`.
- **The import route writes to the database and then to Kafka, without a shared transaction.** If Kafka fails after the batch is committed, the route returns 503 and that batch's valid rows stay `pending`. The production fix is a transactional **outbox** table plus a relay process.
- **Processing runs in two transactions**, so `PROCESSING` is visible while the simulated work runs. A crash between them leaves the attempt `RUNNING`, and redelivery resumes it.
- **The consumer runs inside the API process** (FastAPI lifespan) and handles messages one at a time, so the simulated delay holds up the messages behind it. To scale, run more consumers in the same group (up to the number of partitions) or move the consumer into its own process. The handlers are already safe to run concurrently.
- **The rule constants are hard-coded** in `app/processing/rules.py`. A test parses `policies/DEP-POLICY_v3.md` §2 and fails if the threshold or the ILS-only rule there stops matching the code.
- **The relevance cut-off is coarse.** With a small multilingual model, a deposit-related question that no policy answers (an interest rate, say) can score about as high as a genuinely relevant English question. The cut-off removes clearly unrelated queries; for the rest, the agent's prompt requires it to say the information isn't in the policies. A larger multilingual model or a reranker would tighten this.
- **Chunks can span two sections.** Fixed character windows sometimes cross a section boundary; such a chunk is labelled with every section it overlaps, and citations of any of them are accepted.
- **Elasticsearch runs without security** (`xpack.security.enabled=false`), bound to `127.0.0.1` for local use only. A real deployment would enable TLS and authentication and give the app a read-only role for search.
- **The assistant keeps no memory on the server.** The UI sends the last few turns as `history`; nothing is stored.
- **The live evaluation is a separate, paid step.** `docs/assistant-evaluation.md` is produced by `uv run python -m app.assistant.evaluate` with an API key; the automated tests cover everything around the model without one.
- **No database migration tool.** Compose applies the SQL file once, on first start. A real project would use Alembic.
