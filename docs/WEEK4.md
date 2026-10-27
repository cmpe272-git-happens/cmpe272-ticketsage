# Week 4 Step-by-Step: Mon Nov 16 to Sun Nov 22 (Extras, hardening, tests, feature freeze)

**Goal by Sun Nov 22 (feature freeze):** at least 3 extras working, security and resilience tested, good test coverage with an end-to-end test, demo data seeded on AWS, and everyone's report sections drafted. After Sunday, only bug fixes, tests and documents.

The extras listed below are the default picks from the plan. Swap them if the Sunday Nov 15 sync chose different ones.

## What blocks what

```
Sukruti: guardrails (Mon) ─▶ duplicate detection (Tue) ─▶ Juilee: duplicate warning UI (Wed)
Sukruti: feedback endpoints (Wed) ─▶ Juilee: thumbs up/down UI (Wed–Thu)
Thanzeel + Navaneeth: demo seed data (Fri) ─▶ Sunday freeze deploy and full demo run
Everyone: feature PRs merged by Sat night ─▶ Sunday freeze
```

**Critical path:** every feature PR merged by **Sat Nov 21 night**. Anything not merged by then is cut from the demo.

---

## Mon Nov 16

| # | Who | Task | Depends on |
|---|---|---|---|
| 1 | Thanzeel | Resilience: confirm workers retry and recover; poison messages land in the DLQ; write the "stop the worker, create tickets, restart, it catches up" demo steps | Week 2 workers |
| 2 | Navaneeth | RBAC hardening: check every endpoint's role rules; tests that the wrong role gets 403 | Week 1–3 APIs |
| 3 | Sukruti | Guardrails: prompt-injection filter on ticket text, "not enough information" answer when retrieval is weak; tests | Week 3 RAG |
| 4 | Juilee | Dashboard charts (tickets by status and priority, SLA breaches, AI acceptance rate) | Week 3 `/stats` |

## Tue Nov 17

| # | Who | Task | Depends on |
|---|---|---|---|
| 5 | Thanzeel | Playwright end-to-end test of the main flow (log in → create → AI suggestion → accept → resolve), running in CI | Week 3 features |
| 6 | Navaneeth | Security tests: input validation, oversized input, unauthenticated access; Camunda escalation path (e.g. approval not done in 24 h) | 2 |
| 7 | Sukruti | Duplicate detection: on create, find similar open tickets by vector similarity and return them | 3 |
| 8 | Juilee | Audit log viewer for admins (filter by ticket, user, AI vs human) | Week 2 audit log |

## Wed Nov 18: Midweek sync (20 min)

| # | Who | Task | Depends on |
|---|---|---|---|
| 9 | All | Sync: what is at risk for the freeze? Cut anything that won't make it | none |
| 10 | Thanzeel | Coverage report in CI; confirm auto-deploy on merge to `main` | Week 2 deploy |
| 11 | Sukruti | Feedback loop: thumbs up/down on AI suggestions; when a ticket is resolved, add its fix to the knowledge base | Week 3 AI endpoints |
| 12 | Navaneeth | Polish Camunda flow (or the fallback state machine); add workflow status to the ticket API | Week 3 Camunda |
| 13 | Juilee | Duplicate-ticket warning on the submit form, thumbs up/down buttons, empty and error states on every page | 7, 11 |

## Thu Nov 19

| # | Who | Task | Depends on |
|---|---|---|---|
| 14 | Thanzeel | Final Grafana dashboard for the demo; optional email or Slack notifications from the worker | Week 3 Grafana |
| 15 | Navaneeth | Raise backend API test coverage on tickets, SLA and workflow | 2, 6 |
| 16 | Sukruti | Re-run the evaluation with the final prompts; write `docs/eval/results.md` with numbers for the report and slides | 3, 7 |
| 17 | Juilee | Frontend tests for AI panel, approval page, dashboard | 4, 8, 13 |

## Fri Nov 20

| # | Who | Task | Depends on |
|---|---|---|---|
| 18 | Thanzeel + Navaneeth | Demo seed script: personas (employee, agent, manager, admin), realistic tickets in each state, a few near SLA breach | features merged |
| 19 | Everyone | Draft your report sections (Navaneeth: database, API, workflow; Sukruti: AI/RAG, evaluation, risks; Juilee: introduction, UI, use cases; Thanzeel: architecture, deployment, CI/CD, observability) | Week 3 outline |

## Sat Nov 21: Last day for features

| # | Who | Task |
|---|---|---|
| 20 | Everyone | Final feature PRs reviewed and merged **by tonight** |

## Sun Nov 22: Feature freeze

| # | Who | Task |
|---|---|---|
| 21 | Thanzeel | Deploy the freeze build to AWS, run the seed script, run the full demo script alone; file every bug as an issue |
| 22 | All | 30 min sync: assign the bugs, confirm Thanksgiving-week availability, assign bug-bash pairs for Monday |

---

## Per-person order

**Thanzeel:** 1 → 5 → 9 → 10 → 14 → 18 → 19 → 20 → 21 → 22
**Navaneeth:** 2 → 6 → 9 → 12 → 15 → 18 → 19 → 20 → 22
**Sukruti:** 3 → 7 → 9 → 11 → 16 → 19 → 20 → 22
**Juilee:** 4 → 8 → 9 → 13 → 17 → 19 → 20 → 22
