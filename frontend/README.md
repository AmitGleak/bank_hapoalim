# Deposit Operations — Frontend

A TypeScript web UI for operations staff and bankers. It covers importing deposit files, reviewing how each row was handled, investigating deposits, and starting processing and retries. The banker assistant (agent + RAG) will be added later.

**Stack:** React 19 · TypeScript (strict) · Vite · React Router · TanStack Query · plain CSS with design tokens · Vitest + Testing Library

## Run it

The backend must be running first. Follow steps 1–5 of [backend/README.md](../backend/README.md#running-the-application): `docker compose up -d`, then the API on port 8000.

Then, in a new PowerShell window from the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>.

The dev server proxies `/api/*` to `http://localhost:8000`, so the backend needs no CORS configuration. To use another backend address, set `API_URL` before `npm run dev`:

```powershell
$env:API_URL = "http://localhost:8001"
```

| Command | What it does |
|---|---|
| `npm run dev` | Dev server with hot reload on port 5173 |
| `npm test` | Unit and component tests (Vitest, jsdom) |
| `npm run build` | Strict type check (`tsc -b`) and a production build into `dist/` |
| `npm run gen:api` | Regenerates `src/api/schema.d.ts` from the running API's `/openapi.json`. Run it after changing backend schemas. |

## Demo walkthrough

Use the **identity switcher** in the top-right corner to act as each demo user. Switching clears all cached data, so nothing from the previous user's scope stays on screen.

1. **ops:** go to **Imports** and upload `deposits.xlsx` from the repository root. The batch page fills in live and ends at 7 accepted, 1 duplicate, 1 conflict and 4 invalid, with a reason for each row. Use the outcome chips to filter the rows.
2. **banker (NORTH):** go to **Deposits**. Only NORTH deposits are listed.
   - Click **Process 4 deposits** in *Waiting for processing*.
   - The deposits move to *Processing* and then to their final status: D1002 and D1004 *Review required*, D1001 *Completed*, D1009 *Failed* (the simulated failure).
   - Open **D1009** and click **Retry processing**. The status history updates live and ends in *Completed*.
3. **banker:** open `http://localhost:5173/deposits/D1003`, a SOUTH deposit. It shows "not found or belongs to another branch".
4. **manager (SOUTH):** go to **Deposits** and process the 3 SOUTH deposits. D1008 (USD 50,000) is *Completed*, because USD is never converted for the ILS threshold.

## Screens

| Route | Who | Content |
|---|---|---|
| `/imports` | ops | Upload card (drag and drop or browse; `.xlsx` up to 5 MB, checked again by the server) and the batch list. Other roles see a note pointing to Deposits. |
| `/imports/:batchId` | ops | Outcome tiles, a progress bar while rows are still being consumed, and a row results table with outcome filter and reasons |
| `/deposits` | all | Status tiles for the user's whole scope (click one to filter), status chips, ID search, the deposit table and, for bankers and managers, the **Waiting for processing** panel with one *Process* button per batch |
| `/deposits/:id` | all | Amount and status, details, the decision with its policy reference, **Retry** for failed deposits, a status-history timeline and the processing attempts |

**Live updates:** queries poll every second only while something is in flight, then stop:
- an import batch with pending rows
- any deposit in `PROCESSING`
- a few seconds after a process or retry request, before the consumer picks it up
- an attempt that is queued or running

## How it's built

```
src/
  api/          client.ts (fetch wrapper: X-User header, ApiError), schema.d.ts (generated types)
  users/        UserContext (demo identity, /users/me), UserSwitcher
  imports/      api.ts (queries/mutations), ImportsPage, UploadCard, ImportDetailPage
  deposits/     api.ts, DepositsPage, PendingPanel, DepositDetailPage, StatusTimeline
  components/   Layout (header + tabs), badges, StatTile, Toasts, Feedback
  lib/          format.ts (exact money formatting, dates), hooks.ts (debounce, watch window)
  styles/       theme.css (design tokens), global.css
```

- **Same modules as the backend.** Each feature folder owns its API hooks and screens.
- **Types come from the API.** Response types are generated from FastAPI's OpenAPI document, so a backend schema change shows up as a type error here.
- **Exact money.** Amounts arrive as decimal strings and are formatted with `Intl.NumberFormat` directly, without converting them to floating-point numbers.
- **Authorization is the server's job.** The UI hides actions a role can't perform, but every branch and role check is enforced by the backend. The UI only reflects the result, for example a 404 for another branch's deposit.
- **Per-user cache.** Every query key starts with the current identity, and switching identity clears the cache.

### Theme

The colours, type and shapes follow the public bankhapoalim.co.il site. No logo or brand assets are used.

| Token | Value | Used for |
|---|---|---|
| `--primary` | `#F0000B` | Primary pill buttons, active-tab underline, focus ring, failed states |
| `--navy` | `#03294C` | Brand text, secondary buttons, processing state |
| `--text-muted` | `#525252` | Secondary text and labels |
| `--surface` / `--border` | `#F6F6F6` / `#E5E5E5` | Page background, table rules, card borders |
| Font | Rubik (bundled via `@fontsource`) | All text |

## Tests

`npm test` runs 23 tests:
- **API client:** sends the `X-User` header and the multipart upload, and maps FastAPI error formats (including validation errors) and network failures to `ApiError`.
- **Formatting:** exact money values and calendar dates.
- **Badges:** status and outcome badge mapping.
- **Identity switcher:** shows the server-resolved role and branch, clears the cache and remembers the chosen identity.
- **Helpers:** grouping pending deposits by batch, the in-flight check, and the upload pre-checks.

The full flow was checked by hand in the browser against the real backend and Kafka, starting from an empty database.
