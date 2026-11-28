# TicketSage frontend

React + TypeScript + Vite + Tailwind CSS. Data fetching with TanStack Query, routing with React Router, tests with Vitest + Testing Library, and API mocking with [MSW](https://mswjs.io).

## Run it

Requires **Node.js 22.22+** (React Router 8 and MSW 3 need it).

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The app calls the real backend at `VITE_API_BASE_URL` (default `http://localhost:8000`), so start the backend first (Docker Compose, see the root README). Sign in with an account from the backend's `seed.py`: `employee1@ticketsage.local`, `agent1@ticketsage.local` or `admin1@ticketsage.local`, password `ticketsage`.

No backend running? Use the mock API instead (next section).

## Pages

| Page | Who | What |
|---|---|---|
| `/tickets` My tickets | everyone | Tickets you raised |
| `/tickets/new` New ticket | everyone | Incident or service request; category and priority optional for AI triage; self-service answers from the knowledge base while you type |
| `/tickets/:id` Ticket detail | requester, agents, admins | Fields, SLA, comments, and a service request's manager approval. Agents also get the AI panel (accept / override), lifecycle buttons, "Assign to me", triage and internal notes; admins can approve or reject a request here |
| `/queue` Queue | agents, admins | Open tickets sorted by SLA urgency; filter by group, unrouted or assigned to me |
| `/dashboard` Dashboard | admins | Open tickets, SLA breaches, AI acceptance rate, tickets by status and priority |
| `/approvals` Approvals | admins | Service requests waiting for an IT manager, oldest first; approve or reject each with a note (Camunda, or the in-app fallback) |
| `/audit` Audit log | admins | Every ticket change, AI suggestion and decision; filter by ticket, person, or people vs AI and system |

After sign-in, each role lands on its own home page: employees on My tickets, agents on the queue, admins on the dashboard. The API enforces the same role rules with `403`s; the UI just hides what a role can't use.

The **notifications bell** in the header shows everyone's unread count from `GET /notifications`. Clicking a notification marks it read (`PATCH /notifications/{id}/read`) and opens the ticket. The notification worker writes these in the background, so the bell checks for new ones every 10 seconds. In mock mode, ticket actions create notifications by the worker's rules (`docs/events.md`).

It also runs in Docker Compose with the rest of the stack (`docker compose -f infra/docker-compose.yml up --build` from the repo root), with hot reload from the mounted source. There, the `VITE_*` settings come from the root `.env` instead of `frontend/.env.local`. After changing `package.json`, rebuild with `--renew-anon-volumes` so the container gets the new `node_modules`.

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Dev server on port 5173 (the port the backend's CORS allows) |
| `npm test` | Run the tests once (`npm run test:watch` to keep watching) |
| `npm run lint` | Lint with [Oxlint](https://oxc.rs), including React hooks and accessibility (jsx-a11y) rules |
| `npm run typecheck` | Type-check without building |
| `npm run build` | Type-check and build to `dist/` |
| `npm run e2e` | Playwright end-to-end tests in `e2e/`, in a real browser. Starts the app with the mock API on port 5174; set `E2E_BASE_URL=http://localhost:5173` to run them against a running stack. Needs `npx playwright install chromium` once, or an installed browser with `E2E_CHANNEL=msedge` |

## Mock API (no backend needed)

All API calls go through `src/api/` to `VITE_API_BASE_URL`. To work on the UI without a backend, turn on the mock API. MSW then answers those same requests in the browser from `src/mocks/`, with the same accounts and rules as the backend, and the login page shows one-click demo accounts.

```bash
# frontend/.env.local
VITE_USE_MOCK_API=true
```

See `.env.example`. Mock data lives in memory and resets when the page reloads. Mock mode needs `localhost` or HTTPS (it uses a service worker). The tests always use the same handlers through `msw/node`, whatever this setting is.

## Structure

```
src/
├── api/            fetch client, endpoint functions, request/response types
├── auth/           AuthProvider, useAuth, RequireAuth / RequireRole guards, per-role menus
├── components/     Layout (app shell), tickets/ (AI panel, comments, actions), ui/ building blocks
├── lib/            labels, lifecycle rules (mirrors the backend), SLA status
├── mocks/          MSW handlers and in-memory data that mirror the backend API
├── pages/          one component per route, with its tests next to it
├── test/           Vitest setup and the renderApp() helper
├── AppRoutes.tsx   route table
└── main.tsx        starts the mock API (if on) and renders the app
```

## API contract

The frontend follows [`docs/api.md`](../docs/api.md) (auth, tickets, comments, groups, queues, stats) and [`docs/ai-api.md`](../docs/ai-api.md) (AI suggestions). Types are in `src/api/types.ts`. The mocks copy the backend's rules, so they behave like the real API:

- **Lifecycle:** `src/lib/lifecycle.ts` mirrors `ALLOWED_TRANSITIONS` in `backend/app/services/tickets.py`. The UI only offers allowed moves; anything else gets `409` from the server, and the UI shows its message.
- **Roles:** only agents and admins change status or assign; `GET /tickets/stats` is admin-only.
- **AI:** accept / override return `409` for a stale, already decided, pending or failed suggestion. New tickets get a `pending` suggestion that turns `ready` about 4 seconds later.

If the backend changes a shape, update `src/api/` and `src/mocks/` together. Any `401` on an authenticated request signs the user out and sends them to the login page.

Known backend gaps the UI works around:

- **No user names in the API:** tickets and comments only have user ids, so the UI shows "You", "Agent #4" or "Support team".
- **Internal notes:** `GET /tickets/{id}/comments` returns internal notes to employees too, so the UI filters them out. The backend should filter them as well.
