# TicketSage frontend

React + TypeScript + Vite + Tailwind CSS. Data fetching with TanStack Query, routing with React Router, tests with Vitest + Testing Library, and API mocking with [MSW](https://mswjs.io).

## Run it

Requires **Node.js 22.22+** (React Router 8 and MSW 3 need it).

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The app starts against the **mock API**, so no backend is needed. Sign in with one of the demo accounts shown on the login page (password `ticketsage`).

It also runs in Docker Compose with the rest of the stack (`docker compose -f infra/docker-compose.yml up --build` from the repo root), with hot reload from the mounted source. There, the `VITE_*` settings come from the root `.env` instead of `frontend/.env.local`. After changing `package.json`, rebuild with `--renew-anon-volumes` so the container gets the new `node_modules`.

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Dev server on port 5173 (the port the backend's CORS allows) |
| `npm test` | Run the tests once (`npm run test:watch` to keep watching) |
| `npm run lint` | Lint with [Oxlint](https://oxc.rs), including React hooks and accessibility (jsx-a11y) rules |
| `npm run typecheck` | Type-check without building |
| `npm run build` | Type-check and build to `dist/` |

## Mock API vs. real backend

All API calls go through `src/api/` to `VITE_API_BASE_URL` (default `http://localhost:8000`). In mock mode, MSW intercepts those same requests in the browser and answers from `src/mocks/`. The app code doesn't know the difference, so switching to the real backend is a config change:

```bash
# frontend/.env.local
VITE_USE_MOCK_API=false
VITE_API_BASE_URL=http://localhost:8000
```

See `.env.example`. Mock data lives in memory and resets when the page reloads. The tests use the same handlers through `msw/node`.

## Structure

```
src/
├── api/            fetch client, endpoint functions, request/response types
├── auth/           AuthProvider (token + current user), useAuth, RequireAuth route guard
├── components/     Layout (app shell) and ui/ building blocks (Button, fields, badges, alerts)
├── lib/            display labels and date formatting
├── mocks/          MSW handlers and in-memory data that mirror the backend API
├── pages/          one component per route, with its tests next to it
├── test/           Vitest setup and the renderApp() helper
├── AppRoutes.tsx   route table
└── main.tsx        starts the mock API (if on) and renders the app
```

## API contract the mocks assume

Until `docs/api.md` is published, the mocks follow the table design in `docs/PLAN.md`. Field names are snake_case; types are in `src/api/types.ts`. If the backend differs, update `src/api/` and `src/mocks/handlers.ts` together.

| Method and path | Request | Response |
|---|---|---|
| `POST /auth/login` | JSON `{ email, password }` | `200 { access_token, token_type: "bearer", user }`, `401 { detail }` |
| `GET /auth/me` | `Authorization: Bearer <token>` | `200 user`, `401` |
| `GET /tickets?mine=true` | bearer token | `200 Ticket[]`, newest first |
| `POST /tickets` | `{ type, title, description, category?, priority? }` | `201 Ticket`, `422 { detail: [{ loc, msg }] }` |
| `GET /tickets/{id}` | bearer token | `200 Ticket`, `404` (mocked, not used by the UI yet) |

Values used:

- `user.role`: `employee`, `agent`, `admin`
- `ticket.type`: `incident`, `request`
- `ticket.status`: `new`, `assigned`, `in_progress`, `resolved`, `closed`, `escalated`
- `ticket.priority`: `low`, `medium`, `high`, `critical`, or `null` until triaged
- `ticket.category`: `access`, `software`, `hardware`, `network`, `email`, `cloud`, `other`, or `null` until triaged
- `ticket.number`: `INC-1001` for incidents, `REQ-1002` for requests

Any `401` on an authenticated request signs the user out and sends them to the login page.
