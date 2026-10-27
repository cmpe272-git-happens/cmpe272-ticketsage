# Week 1 Step-by-Step: Tue Oct 27 to Sun Nov 1

**Goal by Sun Nov 1:** a fresh clone runs with `docker compose up`, you can log in and create a ticket through the API (Swagger UI), the frontend shows login and ticket pages against a mock API, and CI is green.

## What blocks what

```
Thanzeel: repo skeleton + Compose (Wed night) ─┬─▶ Navaneeth: models + first migration ─▶ Sukruti: KB tables migration
                                               ├─▶ Juilee: frontend scaffold goes into frontend/
                                               └─▶ Thanzeel: CI ─▶ branch protection
Navaneeth: API contract (Thu) ─────────────────▶ Juilee: mock API matches the real one
Navaneeth: auth + ticket endpoints (Fri) ──────▶ Sunday integration check
```

**The critical path is the repo skeleton.** Thanzeel should push it by **Wed night** so nobody is blocked on Thursday. Until then, everyone works on things that don't need the repo (design, docs, local spikes).

---

## Tue Oct 27 (today): Thanzeel only

| # | Who | Task | Why now |
|---|---|---|---|
| 1 | Thanzeel | Push `README.md` and `docs/PLAN.md` | Team needs to read the plan before kickoff |
| 2 | Thanzeel | Add Navaneeth, Sukruti and Juilee to the GitHub org/repo with write access | Everyone can clone and open PRs |
| 3 | Thanzeel | Send the plan to the team and book the kickoff for Wed (45 min) | Gives them a night to read it |
| 4 | Thanzeel | Request AWS access (AWS Academy / credits) and an LLM API key | These can take days to arrive, and Week 2 needs AWS |

## Wed Oct 28: Kickoff, then parallel work

| # | Who | Task | Output |
|---|---|---|---|
| 5 | **All** | **Kickoff meeting:** confirm stack, roles, sync days (suggest Wed + Sun). Agree on the basics everyone builds against: ticket fields, statuses, roles, support groups, priority levels | Decisions written into `docs/PLAN.md` |
| 6 | Thanzeel | Repo skeleton: folder layout, `.gitignore`, `.env.example`, FastAPI app with `/health`, `infra/docker-compose.yml` with Postgres (pgvector image) + backend. Push to `main` **tonight** | Everyone can start coding Thursday |
| 7 | Navaneeth | Finalize the table design (PLAN.md section 2) and write the **API contract** in `docs/api.md`: endpoints, request and response JSON for auth and tickets | Juilee can build mocks that match |
| 8 | Sukruti | Pick ~20 KB topics (VPN, password reset, MFA, laptop setup, printer, Wi-Fi, email, SSO, software install, cloud access...) and start writing them as markdown in `kb/` | KB content for RAG |
| 9 | Juilee | Sketch wireframes for login, submit ticket, my tickets (paper or Figma). Scaffold Vite + React + TypeScript + Tailwind locally | Ready to push Thursday |

## Thu Oct 29: Build on the skeleton

| # | Who | Task | Depends on |
|---|---|---|---|
| 10 | Thanzeel | GitHub Actions CI: backend lint (ruff) + pytest with a Postgres service; frontend lint + Vitest | 6 |
| 11 | Thanzeel | Create the GitHub Project board and issues for Weeks 1 to 2, with owners and due dates | 5 |
| 12 | Navaneeth | SQLAlchemy models + **first Alembic migration** (users, support_groups, tickets, comments, status history, sla_policies, audit_log) + seed script (3 users per role, groups, SLA policies). Share `docs/api.md` with Juilee | 6, 7 |
| 13 | Juilee | PR: frontend scaffold into `frontend/`: routing, layout, Tailwind, mock API layer built from `docs/api.md` | 6, 7 |
| 14 | Sukruti | Keep writing KB docs. Local spike: load `all-MiniLM-L6-v2`, embed a few docs, check the vector size (384) | none |

## Fri Oct 30: Features

| # | Who | Task | Depends on |
|---|---|---|---|
| 15 | Thanzeel | Turn on branch protection (PR + 1 review + green CI). Add frontend to Compose. Review and merge PRs | 10 |
| 16 | Navaneeth | JWT login endpoint and role checks; ticket CRUD endpoints (create, list mine, get, update) + API tests | 12 |
| 17 | Juilee | Login page, ticket submit form, "my tickets" list against the mock API + a couple of component tests | 13 |
| 18 | Sukruti | Migration for `kb_documents` and `kb_chunks` (vector column), then an ingestion script: chunk docs, embed, store, run a top-5 similarity query + a test | 12 merged |

## Sat Oct 31: Finish and review

| # | Who | Task |
|---|---|---|
| 19 | Everyone | Open your Week 1 PRs. Each PR reviewed by one other person (suggested pairs: Navaneeth ↔ Juilee, Sukruti ↔ Thanzeel) |
| 20 | Thanzeel | Write the README "Getting started" section now that real commands exist |

## Sun Nov 1: Integration check and Week 2 planning

| # | Who | Task |
|---|---|---|
| 21 | Thanzeel | **Integration check:** fresh clone → `docker compose up` → migrate + seed → log in via Swagger → create a ticket → CI green on `main`. File bugs for anything broken |
| 22 | All | 30 min sync: demo what each person built, fix blockers, confirm Week 2 issues |
| 23 | Juilee | If the real auth and ticket endpoints are merged, start swapping the mock API for the real one (a head start on Week 2) |

---

## Per-person checklist

**Thanzeel:** 1 → 2 → 3 → 4 → 5 → 6 → 10 → 11 → 15 → 20 → 21 → 22
**Navaneeth:** 5 → 7 → 12 → 16 → 19 → 22
**Sukruti:** 5 → 8 → 14 → 18 → 19 → 22
**Juilee:** 5 → 9 → 13 → 17 → 19 → 22 → 23
