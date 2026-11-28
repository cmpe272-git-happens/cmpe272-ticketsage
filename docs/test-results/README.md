# Test results

Screenshots of passing test runs, for the report and the "tests and results" part of the grade. Each entry says what was run, on which commit, and how to reproduce it.

## Frontend: lint, typecheck, Vitest, build

![Frontend checks](frontend-checks.png)

- **Commit:** `main` @ `de505a3`, Nov 24, 2026
- **Result:** Oxlint and TypeScript clean; **44 of 44 tests passed** in 10 test files; production build succeeded
- **What the tests cover:**
  - sign-in, redirects and sign-out (`LoginPage`)
  - role-based menus and access (`roles`)
  - My tickets, the new-ticket form, the agent queue, and ticket detail (lifecycle buttons, triage, comments, internal notes)
  - the AI panel (accept, override, needs review, failed, pending)
  - the admin dashboard and the notifications bell
  - the mock API's notification rules
- **Reproduce:**

      cd frontend
      npm ci
      npm run lint
      npm run typecheck
      npm test
      npm run build

The tests render the real pages and talk to the mock API through MSW (`frontend/src/mocks`). The image shows the console output of these commands, captured as text and rendered for readability.

## CI on GitHub

The CI workflow (`.github/workflows/ci.yml`) runs on every pull request and every push to `main`:

- **Backend:** ruff, then pytest against Postgres 16 with pgvector
- **Backend coverage:** pytest-cov publishes `coverage.xml` as the `backend-coverage` CI artifact.
- **Frontend:** the four checks above
- **End-to-end:** the Playwright tests below, in Chromium against the mock API; a failed run uploads the `playwright-report` artifact (screenshots and traces)

![CI run on main](ci-run-main.png)

Latest run on `main`: [CI #61 for `de505a3`](https://github.com/cmpe272-git-happens/cmpe272-ticketsage/actions/runs/45537778285). **Success**: Backend (ruff + pytest) passed in 1m 38s and Frontend passed in 36s; the job summary shows "Test Files 10 passes, Test Results 44 passes".

To reproduce the backend coverage report locally:

      cd backend
      pytest -ra --cov=app --cov-report=term-missing --cov-report=xml:coverage.xml

## Playwright end-to-end tests

![Playwright end-to-end tests](e2e-playwright.png)

- **Commit:** `main` @ `f90d9fc` plus the `frontend/e2e` tests, Nov 26, 2026, in Microsoft Edge
- **Result:** **3 of 3 passed** on the mock API (20 s) and **3 of 3 passed** on the real stack (1.6 min)
- **What the tests do** (`frontend/e2e/*.e2e.ts`), in a real browser, clicking through the UI:
  - **Ticket lifecycle:** an employee files an incident; an agent opens it from the queue, waits for the AI triage, accepts it (the ticket gets Network & VPN and a support group), assigns it, starts work, replies and resolves; the employee then sees the ticket as Resolved and gets the "Your ticket … was resolved" notification
  - **Roles:** each role's home page and menu, an employee blocked from the agent queue, and the admin dashboard tiles
- **Real stack:** FastAPI with Postgres and pgvector, LocalStack SNS and SQS, the AI worker (`LLM_PROVIDER=fake`, real embedding model and KB) and the notification worker, with the demo seed. The new ticket went through the real event path: TicketCreated through SNS to the `ai-events` queue, AI triage citing a past ticket, then the notification worker's events. Most of the 1.5 minutes was the AI worker loading the embedding model on its first search (83 s); after that, a triage takes milliseconds.
- **Reproduce:**

      cd frontend
      npx playwright install chromium     # once; or use an installed browser with E2E_CHANNEL=msedge
      npm run e2e                          # starts the app with the mock API on port 5174

      # Against a running stack (Docker Compose, seeded, KB ingested):
      E2E_BASE_URL=http://localhost:5173 npm run e2e

## Still to add

| Screenshot | Owner |
|---|---|
| Backend pytest run | Navaneeth, Sukruti |
| AI evaluation results (`docs/eval/`) | Sukruti |
