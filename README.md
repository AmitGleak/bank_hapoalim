# Deposit Operations

FDE take-home: a system that imports deposits from Excel, processes them asynchronously against the deposit policy, and lets bankers see what happened to each deposit.

| Part | Folder | Guide |
|---|---|---|
| Backend: FastAPI, Kafka, PostgreSQL | `backend/` | [backend/README.md](backend/README.md): setup, architecture, data model, API, tests |
| Frontend: React + TypeScript | `frontend/` | [frontend/README.md](frontend/README.md): run, screens, demo walkthrough |

## Quick start (Windows PowerShell)

Prerequisites: Docker Desktop (running), [uv](https://docs.astral.sh/uv/) and Node.js 20+.

1. Start the infrastructure, from the repository root:

   ```powershell
   cd backend
   docker compose up -d
   ```

2. Start the API, in the same window:

   ```powershell
   uv sync
   uv run uvicorn app.main:app --port 8000
   ```

3. Start the web UI, in a second window from the repository root:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

4. Open <http://localhost:5173>. As **ops**, upload `deposits.xlsx` from the repository root. Then switch to **banker** or **manager** to process their branch's deposits.

Demo identities, all chosen from the switcher in the UI header:

| User | Role and branch |
|---|---|
| `ops` | Operations: imports files, sees all branches |
| `banker` | Banker, NORTH branch |
| `manager` | Manager, SOUTH branch |

## Status

| Done | Next |
|---|---|
| Excel import with per-row validation, duplicates and conflicts | Policy documents (`policies/`) and RAG retrieval |
| Kafka-based processing, started explicitly and limited to the user's branch | Agent with `get_deposit` / `search_policies` tools |
| Idempotent under redelivery, replay and double clicks | Assistant panel in the UI |
| Branch permissions and audit history | |
| UI: imports, deposits, processing, retry | |
