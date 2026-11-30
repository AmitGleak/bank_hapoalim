# Deposit Operations

FDE take-home: a system that imports deposits from Excel, processes them asynchronously against the deposit policy, lets bankers see what happened to each deposit, and answers their questions with a read-only assistant grounded in the bank's (mock) Hebrew policies.

New to the project? Start with the [design document](docs/design.md): a diagram of the application's main components and a table of their technologies.

| Part | Folder | Guide |
|---|---|---|
| Backend: FastAPI, Kafka, PostgreSQL, Elasticsearch, Claude Haiku 5.5 agent | `backend/` | [backend/README.md](backend/README.md): setup, architecture, RAG, agent, data model, API, tests |
| Frontend: React + TypeScript, Hebrew right-to-left | `frontend/` | [frontend/README.md](frontend/README.md): run, screens, demo walkthrough |
| Policy documents (Hebrew) | `policies/` | Four mock policies with versions, status, allowed roles and numbered sections |

## Quick start (Windows PowerShell)

Prerequisites: Docker Desktop (running, with at least 4 GB of memory), [uv](https://docs.astral.sh/uv/) and Node.js 20+. An NVIDIA GPU is optional; embeddings use it when present. An Anthropic API key is needed only for the assistant.

1. Start the infrastructure (Postgres, Kafka, Elasticsearch), from the repository root:

   ```powershell
   cd backend
   docker compose up -d
   ```

2. Install, index the policies, and start the API, in the same window. The first `uv sync` downloads PyTorch with CUDA, which is several GB.

   ```powershell
   uv sync
   uv run python -m app.policies.index
   ```

   For the assistant, set your key in this window. It's never written to any file in the repository.

   ```powershell
   $env:ANTHROPIC_API_KEY = "<your key>"
   ```

   ```powershell
   uv run uvicorn app.main:app --port 8000
   ```

3. Start the web UI, in a second window from the repository root:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

4. Open <http://localhost:5173>.
   - As **ops**, upload `deposits.xlsx` from the repository root.
   - Switch to **banker** or **manager** to process their branch's deposits.
   - Ask the assistant (עוזר) why D1002 was sent to review.

Demo identities, all chosen from the switcher in the UI header:

| User | Role and branch |
|---|---|
| `ops` | Operations: imports files, sees all branches |
| `banker` | Banker, NORTH branch |
| `manager` | Manager, SOUTH branch; also the only role that may read the manager-only policy |

## What's implemented

- Excel import with per-row validation, duplicates and conflicts.
- Kafka-based processing, started explicitly and limited to the user's branch, and idempotent under redelivery, replay and double clicks.
- Branch permissions, enforced on the server, and an audit history for every status change.
- Four Hebrew policies indexed in Elasticsearch: character chunking, multilingual embeddings on CUDA, and hybrid search with role and active-version filters applied **before** anything reaches the model.
- A Claude Haiku 5.5 agent with two read-only tools (`get_deposit`, `search_policies`), verified citations (document, version, section) and a tool-call trace.
- A Hebrew right-to-left UI: imports, deposits, processing, retry and the assistant.
- Tests: 71 backend (including real Elasticsearch searches and a stubbed agent) and 27 frontend.
- A live evaluation script, `uv run python -m app.assistant.evaluate`. It runs 9 scenarios against Claude and writes `docs/assistant-evaluation.md`, and it needs an API key.
