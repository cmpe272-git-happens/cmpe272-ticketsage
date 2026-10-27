# Week 3 Step-by-Step: Mon Nov 9 to Sun Nov 15 (AI and workflow)

**Goal by Sun Nov 15:** create a ticket → AI suggests category, priority and group plus a fix with cited sources → agent accepts or overrides → resolve, with events and a full audit trail. SLA timers fire warnings. The Camunda approval workflow works, or we have decided to fall back. Basic metrics and dashboards are up. Report outline is agreed.

## What blocks what

```
Sukruti: AI response format (Sun/Mon) ─▶ Juilee: AI panel UI (Mon–Tue)
Sukruti: AI triage worker (Mon) ─▶ RAG with citations (Tue) ─▶ accept/override endpoints (Wed) ─▶ Juilee wires accept/override (Wed)
Navaneeth: SLA due dates (Mon) ─▶ SLA monitor worker (Mon–Tue)
Navaneeth: Camunda in Compose + BPMN (Tue) ─▶ external task worker (Wed) ─▶ approval endpoint (Thu) ─▶ Juilee approval page (Fri)
Thanzeel: /metrics + logs (Mon) ─▶ Prometheus + Grafana (Tue) ─▶ deploy everything to AWS (Thu)
```

**Critical path:** RAG with citations by Tue night. This is the centerpiece of the demo. **Camunda timebox:** if the approval flow does not run end to end by Fri Nov 13, switch to the in-app state machine on Sunday and record Camunda as "designed, partially integrated".

---

## Mon Nov 9

| # | Who | Task | Depends on |
|---|---|---|---|
| 1 | Sukruti | AI triage worker: consumes `TicketCreated`, calls `classify`, saves to `ai_suggestions`, writes to the audit log | Week 2 classify, events |
| 2 | Navaneeth | SLA: set `sla_due_at` on create from `sla_policies`; SLA monitor worker checks every minute and publishes `SLAWarning` at 80% of the time and `SLABreached` at 100% | Week 2 events |
| 3 | Thanzeel | `/metrics` endpoint (Prometheus client): request count and latency, tickets created, AI call latency. Structured JSON logs with a request id | none |
| 4 | Juilee | AI panel in the ticket detail page against a mock built from Sukruti's response format | AI response format |

## Tue Nov 10

| # | Who | Task | Depends on |
|---|---|---|---|
| 5 | Sukruti | RAG: retrieve the top 5 chunks for a ticket, prompt the LLM to answer **only** from them, return the answer plus source document titles; save to `ai_suggestions`. Merge **tonight** | 1, Week 2 ingestion |
| 6 | Navaneeth | Camunda 7 in Compose; model the approval BPMN in `workflows/` (request → manager approval → fulfil → close, with a reject path) | none |
| 7 | Thanzeel | Prometheus + Grafana in Compose; first dashboard (requests, latency, tickets, SQS queue depth) | 3 |
| 8 | Juilee | Show SLA due time and a warning badge on the queue and detail pages | 2 |

## Wed Nov 11: Midweek sync (20 min). Veterans Day

| # | Who | Task | Depends on |
|---|---|---|---|
| 9 | All | Sync: AI demo on a local machine; Camunda progress check | none |
| 10 | Sukruti | Accept / override endpoints for AI suggestions (updates the ticket, marks `accepted`, writes the audit log) | 5 |
| 11 | Navaneeth | Python external-task worker for Camunda; start a process when a service request is created | 6 |
| 12 | Juilee | Connect the AI panel to the real endpoints, including accept and override | 5, 10 |
| 13 | Thanzeel | Draft the 3 demo personas and demo script v0 (`docs/demo-script.md`) | none |

## Thu Nov 12

| # | Who | Task | Depends on |
|---|---|---|---|
| 14 | Navaneeth | Manager approval endpoint (approve or reject) that completes the Camunda task; `GET /stats` for the admin dashboard (counts by status, priority, SLA breaches, AI acceptance rate) | 11 |
| 15 | Sukruti | Basic guardrail: if confidence is low or retrieval finds nothing relevant, mark "needs human review" and say so instead of guessing; tests with the LLM mocked | 5 |
| 16 | Thanzeel | Retries with backoff on LLM and SQS calls; deploy the whole stack (with Camunda, Grafana) to AWS and check memory use | 7 |
| 17 | Juilee | Self-service suggestions on the submit form (show KB answers while the employee types) | 5 |

## Fri Nov 13: Camunda timebox

| # | Who | Task | Depends on |
|---|---|---|---|
| 18 | Navaneeth | Get a service request through approval end to end. **If it doesn't work by tonight, tell Thanzeel** | 14 |
| 19 | Sukruti | Run the 30-ticket evaluation: classification accuracy, and whether RAG answers cite the right docs. Save results in `docs/eval/` | 15, Week 2 eval set |
| 20 | Juilee | Approval page for managers; admin dashboard v1 using `/stats` | 14 |
| 21 | Thanzeel | README: architecture diagram, updated setup instructions | none |

## Sat Nov 14

| # | Who | Task |
|---|---|---|
| 22 | Everyone | Open and review PRs; everything merged by Sat night |
| 23 | Juilee | Draft the report outline from the Canvas template and share it with the team |

## Sun Nov 15: Integration check and decisions

| # | Who | Task |
|---|---|---|
| 24 | Thanzeel | **Check on AWS:** run demo script v0. Every core feature should work at least roughly. File bugs |
| 25 | All | 30 min sync: **Camunda go / fall back decision**. Pick the extras for Week 4 (at least 3). Agree on the report outline and who writes which section |

---

## Per-person order

**Thanzeel:** 3 → 7 → 9 → 13 → 16 → 21 → 22 → 24 → 25
**Navaneeth:** 2 → 6 → 9 → 11 → 14 → 18 → 22 → 25
**Sukruti:** 1 → 5 → 9 → 10 → 15 → 19 → 22 → 25
**Juilee:** 4 → 8 → 9 → 12 → 17 → 20 → 22 → 23 → 25
