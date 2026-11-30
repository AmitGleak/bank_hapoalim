# Deposit Operations — Frontend

A TypeScript web UI for operations staff and bankers, in **Hebrew, right-to-left**. It covers importing deposit files, reviewing how each row was handled, investigating deposits, starting processing and retries, and asking the banker assistant (agent + RAG) questions with cited answers.

**Stack:** React 19 · TypeScript (strict) · Vite · React Router · TanStack Query · plain CSS with design tokens · Vitest + Testing Library

## Run it

The backend must be running first. Follow steps 1–5 of [backend/README.md](../backend/README.md#running-the-application): `docker compose up -d`, index the policies, then the API on port 8000. For the assistant, set `ANTHROPIC_API_KEY` in the API's window.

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

Use the **identity switcher** in the top-left corner (the inline end in right-to-left) to act as each demo user. Switching clears all cached data, so nothing from the previous user's scope stays on screen.

1. **ops:** go to **קליטה** (Imports) and upload `deposits.xlsx` from the repository root. The batch page fills in live and ends at 7 accepted, 1 duplicate, 1 conflict and 4 invalid, with a Hebrew reason for each row. Use the outcome chips to filter the rows.
2. **banker (NORTH):** go to **הפקדות** (Deposits). Only NORTH deposits are listed.
   - Click **עיבוד 4 הפקדות** (process 4 deposits) in *ממתינות לעיבוד* (waiting for processing).
   - The deposits move to *בעיבוד* (processing) and then to their final status: D1002 and D1004 *נדרשת בדיקה* (review required), D1001 *הושלם* (completed), D1009 *נכשל* (failed, the simulated failure).
   - Open **D1009** and click **ניסיון חוזר** (retry). The status history updates live and ends in *הושלם*.
3. **banker:** open `http://localhost:5173/deposits/D1003`, a SOUTH deposit. It shows that the deposit wasn't found or belongs to another branch.
4. **manager (SOUTH):** process the 3 SOUTH deposits. D1008 (USD 50,000) is *הושלם*, because USD is never converted for the ILS threshold.
5. **Assistant** (needs the API key): open D1002 and click **שאלו את העוזר על הפקדה זו** (ask the assistant about this deposit). Then try the suggested questions:
   - "למה D1002 הועברה לבדיקה?" (why was D1002 sent to review?): the answer cites `DEP-POLICY v3 §2`, and the trace shows both tools.
   - The routing-code question: a banker gets "not available"; as **manager**, the same question returns the code with a `DEP-MANAGER v1 §2` citation.
   - The interest-rate question: the policies don't cover it, so the answer says so.

## Screens

| Route | Who | Content |
|---|---|---|
| `/imports` | ops | Upload card (drag and drop or browse; `.xlsx` up to 5 MB, checked again by the server) and the batch list. Other roles see a note pointing to Deposits. |
| `/imports/:batchId` | ops | Outcome tiles, a progress bar while rows are still being consumed, and a row results table with outcome filter and reasons |
| `/deposits` | all | Status tiles for the user's whole scope (click one to filter), status chips, ID search, the deposit table and, for bankers and managers, the *waiting for processing* panel with one process button per batch |
| `/deposits/:id` | all | Amount and status, details, the decision with its policy reference, **retry** for failed deposits, a status-history timeline, the processing attempts, and a link to ask the assistant about this deposit |
| `/assistant?deposit=` | all | Chat with the read-only assistant: an optional deposit context chip, suggested questions, answers with inline citation chips and a sources list (archived versions flagged), and a collapsible **"מה העוזר עשה"** (what the assistant did) trace of tool calls, inputs and results |

**Live updates:** queries poll every second only while something is in flight, then stop:
- an import batch with pending rows
- any deposit in `PROCESSING`
- a few seconds after a process or retry request, before the consumer picks it up
- an attempt that is queued or running

## How it's built

```
src/
  api/          client.ts (fetch wrapper: X-User header, ApiError), schema.d.ts (generated types)
  i18n/         he.ts: every UI string, Hebrew labels for statuses and outcomes, Hebrew plural forms
  users/        UserContext (demo identity, /users/me), UserSwitcher
  imports/      api.ts (queries/mutations), ImportsPage, UploadCard, ImportDetailPage
  deposits/     api.ts, DepositsPage, PendingPanel, DepositDetailPage, StatusTimeline
  assistant/    api.ts, AssistantPage, AnswerText (citation chips)
  components/   Layout (header + tabs), badges, StatTile, Toasts, Feedback
  lib/          format.ts (he-IL money and dates), hooks.ts (debounce, watch window)
  styles/       theme.css (design tokens), global.css
```

- **Same modules as the backend.** Each feature folder owns its API hooks and screens.
- **Types come from the API.** Response types are generated from FastAPI's OpenAPI document, so a backend schema change shows up as a type error here.
- **Right-to-left done properly.**
  - The page is `<html lang="he" dir="rtl">`.
  - The CSS uses logical properties (`text-align: start/end`, `border-inline-start`, `inset-inline-end`), so the layout mirrors rather than being patched.
  - Latin and number fragments are wrapped in `<bdi>` so they keep their order inside Hebrew text. This covers deposit IDs, amounts, batch IDs and policy references.
  - Citation markers in the assistant's answers are rendered as left-to-right chips.
- **Hebrew everywhere.** UI text comes from `i18n/he.ts`, and the server sends its reasons and error messages in Hebrew. Status codes stay English in the API and are labelled in the UI.
- **Exact money.** Amounts arrive as decimal strings and are formatted with `Intl.NumberFormat('he-IL')` directly, without converting them to floating-point numbers.
- **Authorization is the server's job.** The UI hides actions a role can't perform, but every branch and role check is enforced by the backend. That includes which policy text the assistant may see. The UI only reflects the result, for example a 404 for another branch's deposit.
- **Per-user cache.** Every query key starts with the current identity, and switching identity clears the cache.
- **Only verified sources.** The sources list shows only citations the server verified against the passages it retrieved. A citation the model wrote without retrieving it is shown struck through in the text and listed as unverified.

### Theme

The colours, type and shapes follow the public bankhapoalim.co.il site. No logo or brand assets are used.

| Token | Value | Used for |
|---|---|---|
| `--primary` | `#F0000B` | Primary pill buttons, active-tab underline, focus ring, failed states |
| `--navy` | `#03294C` | Brand text, secondary buttons, processing state, citation chips |
| `--text-muted` | `#525252` | Secondary text and labels |
| `--surface` / `--border` | `#F6F6F6` / `#E5E5E5` | Page background, table rules, card borders |
| Font | Rubik, including its Hebrew subset (bundled via `@fontsource`) | All text |

## Tests

`npm test` runs 27 tests:
- **API client:** sends the `X-User` header and the multipart upload, and maps FastAPI error formats (including validation errors) and network failures to `ApiError`.
- **Formatting (he-IL):** exact money values, calendar dates, and Hebrew singular and plural forms.
- **Badges:** Hebrew status and outcome labels and tones, and a spinner only on a live processing status.
- **Identity switcher:** shows the server-resolved role and branch in Hebrew, clears the cache and remembers the chosen identity.
- **Assistant answers:** citation markers are split out, normalised, isolated left-to-right, and unverified ones are marked.
- **Helpers:** grouping pending deposits by batch, the in-flight check, and the upload pre-checks.

The Hebrew right-to-left flow (import, processing, retry, branch isolation, and the assistant's deposit context and "not configured" message) was checked by hand in the browser against the real backend, Kafka and Elasticsearch, starting from an empty database.
