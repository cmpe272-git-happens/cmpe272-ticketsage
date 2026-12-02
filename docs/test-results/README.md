# Test results

Screenshots of passing test runs, for the report and the "tests and results" part of the grade. Each entry says what was run, on which commit, and how to reproduce it. The screenshots were taken during development; the current totals are below.

## Final totals (`main` @ `e376fca`, Dec 2, 2026)

From [CI run #220](https://github.com/cmpe272-git-happens/cmpe272-ticketsage/actions/runs/46801363322), all three jobs green:

| Suite | Result |
|---|---|
| Backend: ruff, ruff format, pytest against Postgres 16 + pgvector | **508 passed, 5 skipped** (the LocalStack tests; CI uses moto), **88% line coverage** of `app/` |
| Frontend: oxlint, TypeScript, Vitest, production build | **88 of 88 tests passed** in 14 test files |
| End-to-end: Playwright in Chromium against the mock API | **5 of 5 passed** (login with the password toggle, two role tests, ticket lifecycle, queue filter and sort) |

Navaneeth's independent test and security review is in [`docs/testing/NAVANEETH_TEST_REPORT.md`](../testing/NAVANEETH_TEST_REPORT.md).

## Frontend: lint, typecheck, Vitest, build

![Frontend checks](frontend-checks.png)

- **Commit:** `main` @ `de505a3`, Nov 24, 2026 (88 tests on the final `main`, see the totals above)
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

The screenshot shows an earlier run on `main`, [CI #61 for `de505a3`](https://github.com/cmpe272-git-happens/cmpe272-ticketsage/actions/runs/45537778285). **Success**: Backend (ruff + pytest) passed in 1m 38s and Frontend passed in 36s; the job summary shows "Test Files 10 passes, Test Results 44 passes".

To reproduce the backend coverage report locally:

      cd backend
      pytest -ra --cov=app --cov-report=term-missing --cov-report=xml:coverage.xml

## Playwright end-to-end tests

![Playwright end-to-end tests](e2e-playwright.png)

- **Commit:** `main` @ `f90d9fc` plus the `frontend/e2e` tests, Nov 26, 2026, in Microsoft Edge (3 tests then; the login and queue tests were added later, 5 on the final `main`)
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

## Backend: AI, RAG and KB tests (pytest)

![AI, RAG and KB tests](ai-tests.png)

- **Commit:** `main` @ `2cdeeae`, Nov 29, 2026
- **Result:** **327 of 327 tests passed** in 18 test files (10.7 s), against Postgres 16 with pgvector
- **No paid API calls:** the LLM is a fake (`LLM_PROVIDER=fake`), so the tests need no API key; the MiniLM embedding model runs locally
- **What the tests cover:**
  - masking personal data and secrets before the LLM (`test_pii`) and the prompt-injection filter (`test_injection`)
  - classification: structured output, retry on invalid output, low confidence flagged for review (`test_classify`)
  - RAG: the 0.35 score cut-off, at most 5 sources, citations checked, no answer when nothing matches (`test_rag`)
  - KB ingestion and search, filtered by role (`test_kb_ingest_search`), and self-service answers (`test_kb_suggest`)
  - the AI worker, saved suggestions, accept / override, thumbs up / down (`test_ai_*`)
  - duplicate detection, the OpenAI and Anthropic adapters (mocked), and the evaluation scoring
- **Reproduce** (with an empty test database):

      cd backend
      LLM_PROVIDER=fake pytest tests/test_ai_*.py tests/test_classify.py tests/test_rag.py \
        tests/test_kb_*.py tests/test_duplicates.py tests/test_injection.py tests/test_pii.py \
        tests/test_llm_adapters.py tests/test_eval_*.py tests/test_self_service_migration.py

The image shows the console output, captured as text and rendered for readability.

## AI evaluation (real LLM)

![AI evaluation summary](ai-eval.png)

- **Runs:** 4 runs of the evaluation script with a real LLM, Nov 25–26, 2026 (about 13 cents in total)
- **Result:** the improved prompt (`classify_v2` + `rag_v1`, the demo setup) got category, priority and group all right on **83%** of 30 labelled tickets (59% with the first prompt) and **80%** of 10 new hold-out tickets, cited the right KB article **96%** of the time, and rated **no urgent ticket too low**
- **Also:** 0 of 7 prompt-injection attacks changed the outcome; duplicate detection caught 8 of 10 pairs with no false alarms
- **Details:** [`docs/eval/results.md`](../eval/results.md) has the findings and limits; [`docs/eval/results/`](../eval/results/) has every answer per ticket
- **Reproduce** (calls a paid LLM, about 5 cents per run; without `--confirm` it only prints the planned calls):

      cd backend
      python -m app.eval.run --confirm                                                 # 30 labelled tickets
      python -m app.eval.run --confirm --tickets ../docs/eval/holdout_tickets.json     # 10 hold-out tickets

The image is a summary of `docs/eval/results.md`, rendered for readability.

## Full backend suite

The full backend run (508 passed, 5 skipped, 88% coverage) is in the CI job log of [run #220](https://github.com/cmpe272-git-happens/cmpe272-ticketsage/actions/runs/46801363322) and its `backend-coverage` artifact; there is no separate screenshot.
