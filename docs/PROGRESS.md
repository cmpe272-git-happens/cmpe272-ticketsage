# Team Progress Report: Sat Nov 7, 2026

**Team Git Happens** · TicketSage · status at the end of Week 2, day 6 (plan: [WEEK1.md](WEEK1.md), [WEEK2.md](WEEK2.md))

Sources: GitHub issues #2 to #109 (created from the weekly plans), PRs #1 and #110 to #112, and the commit history on `main` as of Nov 7.

## Summary

- **Done (4 PRs merged):** repo skeleton with FastAPI `/health` and Docker Compose; the frontend scaffold with login, My Tickets and New Ticket pages on a mock API (11 tests); the first 20 knowledge-base docs; KB chunking, embedding, ingestion and top-5 vector search (18 tests).
- **Behind plan:** by today, all of Week 1 and nearly all of Week 2 should be merged. **7 of 16 Week 1 issues** (#2 to #17) and **none of the 23 Week 2 tasks** are finished. Each of the four people owns open tasks that were due, and three items are on the plan's critical path.
- **Biggest blocker:** there is no backend data layer yet: no `docs/api.md` contract, no SQLAlchemy models or Alembic migration, and no auth or ticket endpoints (Navaneeth, #5, #9, #13). The frontend's real-API swap, the KB migration, the lifecycle and every Week 2 backend task depend on it.
- **Second blocker:** no CI, no branch protection, no AWS and no LLM key yet (Thanzeel, #3, #8, #12, #31). Week 3 AI work needs the LLM key on Monday.
- **Issue housekeeping:** issues #7, #10 and #14 were delivered by PR #110 but are still open, because the PR referenced the plan's task numbers (#9, #13, #17) instead of the issue numbers. Issue #15 is mostly done by PR #112 (only the Alembic migration is left).

## Per person

### Thanzeel Hassan (team lead, platform, DevOps)

**Done**

| Item | Evidence |
|---|---|
| Plan, README and week-by-week plans pushed (Week 1 task 1) | commits on Oct 27 |
| Kickoff decisions (#4, all) | closed Oct 30 |
| Repo skeleton: FastAPI `/health`, Postgres (pgvector) + backend in Compose, `.env.example` (#2) | PR #1, merged Oct 28 |
| Created the GitHub issues for the whole plan (Week 1 task 11) | issues #3 to #109 |
| Reviewed and merged PRs #110, #111, #112 | approved and merged Nov 7 |

**Pending and overdue**

| Issue | Task | Was due | Notes |
|---|---|---|---|
| #3 | AWS access and LLM API key | Oct 27 | Blocks #31 and Sukruti's #33 (Thu Nov 5) |
| #8 | GitHub Actions CI (ruff + pytest, frontend lint + Vitest) | Oct 29 | No `.github/workflows/` in the repo |
| #12 | Branch protection; frontend in Docker Compose | Oct 30 | `main` is not protected; Compose has only `db` and `backend` |
| #16 | README "Getting started" | Oct 31 | |
| #17 | Week 1 integration check | Nov 1 | |
| #18 | LocalStack + `ticket-events` queue and DLQ | Nov 2 | Critical path |
| #19 | Event schema in `docs/events.md` | Nov 2 | Critical path |
| #23 | Event publisher with retries | Nov 3 | Critical path: Navaneeth's #28 waits on it |
| #27 | Notification worker | Nov 4 | |
| #31 | AWS EC2, SQS, IAM; first manual deploy | Nov 5 | Needs #3 |
| #35 | Deploy workflow on merge to `main` | Nov 6 | Needs #8, #31 |
| #39 | Week 2 integration check on AWS | Nov 8 (tomorrow) | |

### Navaneeth Puklath (backend, database, workflow)

**Done:** kickoff (#4). No commits, branches or PRs in the repo yet.

**Pending and overdue**

| Issue | Task | Was due | Notes |
|---|---|---|---|
| #5 | Table design + API contract in `docs/api.md` | Oct 28 | Juilee built mocks from `PLAN.md` instead and listed her assumed contract in `frontend/README.md` |
| #9 | SQLAlchemy models, first Alembic migration, seed script | Oct 29 | Blocks the KB migration (#15) and most Week 2 work |
| #13 | JWT login, role checks, ticket CRUD with tests | Oct 30 | Blocks Juilee's #22 (real-API swap) |
| #20 | Lifecycle state machine with role rules | Nov 2 | |
| #24 | Assignment, support group and queue endpoints | Nov 3 | |
| #28 | Publish events on ticket changes; comments endpoints | Nov 4 | Also needs #23 |
| #32 | Audit log service | Nov 5 | |
| #36 | `GET /notifications` and mark-as-read | Nov 6 | |

Also open for him: confirm the SLA times in KB-0020 against the `sla_policies` seed data (asked in PR #111).

### Sukruti Shah (AI, RAG, knowledge base)

**Done**

| Item | Evidence |
|---|---|
| First 20 KB docs: 15 guides, 5 policies, covering all 4 support groups and demo scenarios 1 and 3 (#6) | PR #111, merged Nov 7 |
| Embedding spike: `all-MiniLM-L6-v2`, 384 dimensions, section chunking beats whole-doc (#11) | PR #112 |
| KB models (`vector(384)` + HNSW index), chunking, `python -m app.kb.ingest`, `search_kb()` top-k; 18 tests (#15, mostly) | PR #112, merged Nov 7 |

PR #112 also covers most of Week 2 task 13 (#29, the re-runnable ingestion command). What is left there is the resolved tickets input from #25.

**Pending and overdue**

| Issue | Task | Was due | Notes |
|---|---|---|---|
| #15 | Alembic migration for KB tables | Oct 30 | Waiting on Navaneeth's #9; `--create-tables` is the stopgap |
| #21 | Finish the KB: 30 to 50 docs | Nov 2 | 20 so far |
| #25 | ~100 synthetic resolved tickets | Nov 3 | |
| #29 | Ingestion pipeline (include resolved tickets) | Nov 4 | Mostly done in #112; close once #25 is ingested |
| #33 | Classification prompt v1 | Nov 5 | Needs the LLM key (#3) |
| #37 | Labeled evaluation set (30 tickets) | Nov 6 | |
| #40 | Share the AI response format with Juilee | Nov 8 (tomorrow) | Juilee needs it Monday for #44 |

### Juilee Giramkar (frontend, UX, report lead)

**Done**

| Item | Evidence |
|---|---|
| Wireframes for login, submit ticket and My Tickets (#7) | `docs/wireframes.md`, PR #110 |
| Vite + React + TypeScript + Tailwind scaffold, routing, layout, MSW mock API (#10) | PR #110, merged Nov 7 |
| Login page, New Ticket form, My Tickets list; 11 Vitest tests; screenshots (#14) | PR #110 |

#7, #10 and #14 can be closed.

**Pending and overdue**

| Issue | Task | Was due | Notes |
|---|---|---|---|
| #22 | Swap mock API for real endpoints; agent queue page | Nov 2 | The swap waits on #13; the queue page can be built on the mock |
| #26 | Ticket detail page | Nov 3 | Can be built on the mock |
| #30 | Status-change buttons and comments UI | Nov 4 | Needs #20 for the transition rules |
| #34 | Role-based navigation | Nov 5 | Can be built now (roles exist in the mock) |
| #38 | Notifications bell; frontend tests for queue and detail pages | Nov 6 | Needs #36 |

## Shared items

| Issue | Task | Status |
|---|---|---|
| #4 | Kickoff decisions | Done |
| Week 1 tasks 19, 22; Week 2 tasks 10, 23, 25 | PR reviews, syncs | Reviews happened (Thanzeel approved #110 to #112). Suggested pairs (Navaneeth ↔ Juilee) haven't been used yet since Navaneeth has no PRs |

## Progress against the plan

| Week | Tasks (issues) | Done | Open and overdue |
|---|---|---|---|
| Week 1 (Oct 27 to Nov 1) | 16 issues (#2 to #17) | 7 (#2, #4, #6, #7, #10, #11, #14; #15 partial) | #3, #5, #8, #9, #12, #13, #15, #16, #17 |
| Week 2 (Nov 2 to Nov 8) | 23 issues (#18 to #40) | 0 (#29 mostly done) | 21 past due, 2 due tomorrow (#39, #40) |
| Weeks 3 to 5 (Nov 9 to Dec 1) | 69 issues (#41 to #109) | not started, as planned | none yet |

Week 3 starts Monday and assumes Week 2 is finished: AI triage on `TicketCreated` (#41) needs events, the SLA monitor (#42) needs tickets, and the AI panel (#51) needs real endpoints. Without catch-up this weekend, Week 3 slips too.

## Recommended catch-up order

1. **Navaneeth:** #9 models + migration + seed, then #13 auth and ticket endpoints, then #5 `docs/api.md` (use Juilee's assumed contract in `frontend/README.md` as a starting point). This unblocks Juilee, Sukruti's migration and the rest of Week 2.
2. **Thanzeel:** #3 LLM key and AWS access (they take days), #8 CI, then #19 + #18 + #23 so Navaneeth can wire events in. Then #12 branch protection and the frontend in Compose.
3. **Sukruti:** #33 classification prompt as soon as the key arrives (tests can mock the LLM now), #25 resolved tickets, #21 more docs, #40 response format for Juilee.
4. **Juilee:** pages that don't need the real API: #34 navigation, #26 ticket detail and the queue page from #22, on the mock. Then swap to the real API when #13 lands.
5. **Housekeeping:** close #7, #10 and #14; reference issue numbers (not plan task numbers) in PR bodies with "Closes #N" so issues close on merge.

Sunday's sync (Week 2 task 25) is a good place to agree on a revised date for the Week 2 goal and decide whether anything from Week 3 should move to the fallback plan early.
