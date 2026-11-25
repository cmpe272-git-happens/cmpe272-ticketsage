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
- **Frontend:** the four checks above

![CI run on main](ci-run-main.png)

Latest run on `main`: [CI #61 for `de505a3`](https://github.com/cmpe272-git-happens/cmpe272-ticketsage/actions/runs/45537778285). **Success**: Backend (ruff + pytest) passed in 1m 38s and Frontend passed in 36s; the job summary shows "Test Files 10 passes, Test Results 44 passes".

## Still to add

| Screenshot | Owner |
|---|---|
| Backend pytest run | Navaneeth, Sukruti |
| Playwright end-to-end test | Thanzeel |
| AI evaluation results (`docs/eval/`) | Sukruti |
