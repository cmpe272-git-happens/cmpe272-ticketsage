# Week 2 Step-by-Step: Mon Nov 2 to Sun Nov 8 (Ticket lifecycle and messaging)

**Goal by Sun Nov 8:** the full ticket lifecycle works in the UI (create → assign → in progress → resolve → close), every change publishes an event to SQS, the notification worker consumes them, and the app is reachable on AWS.

## What blocks what

```
Thanzeel: LocalStack + event schema (Mon) ─▶ Thanzeel: event publisher (Tue) ─▶ Navaneeth: emit events on changes (Wed)
                                                                              └▶ Thanzeel: notification worker (Wed)
Navaneeth: lifecycle + assignment API (Mon–Tue) ─▶ Juilee: agent queue + ticket detail on real API (Tue–Wed)
Sukruti: full KB + resolved tickets (Mon–Tue) ─▶ Sukruti: ingestion pipeline (Wed) ─▶ classification prompt v1 (Thu)
Thanzeel: AWS EC2 + real SQS (Thu) ─▶ deploy workflow (Fri) ─▶ Sunday check runs on AWS
```

**Critical path:** the event publisher by Tue night, so Navaneeth can wire events in on Wednesday. The LLM API key must be in hand by Thursday for Sukruti.

---

## Mon Nov 2

| # | Who | Task | Depends on |
|---|---|---|---|
| 1 | Thanzeel | Add LocalStack to Compose with an init script that creates the `ticket-events` queue and its dead-letter queue (`ticket-events-dlq`, 3 receive attempts) | Week 1 skeleton |
| 2 | Thanzeel | Write `docs/events.md`: event names (TicketCreated, TicketAssigned, TicketStatusChanged, CommentAdded, SLAWarning, SLABreached, TicketResolved, TicketClosed) and the JSON payload shared by all of them | none |
| 3 | Navaneeth | Lifecycle state machine: allowed transitions and which role may make each, with unit tests | Week 1 ticket API |
| 4 | Sukruti | Finish the knowledge base: 30 to 50 markdown docs in `kb/` | Week 1 docs |
| 5 | Juilee | Swap the mock API for the real login and ticket endpoints; build the agent queue page | Week 1 endpoints merged |

## Tue Nov 3

| # | Who | Task | Depends on |
|---|---|---|---|
| 6 | Thanzeel | Event publisher module (`publish(event_type, payload)`) with retries and a test against LocalStack. Merge **tonight** | 1, 2 |
| 7 | Navaneeth | Assignment endpoints, support groups and queue endpoints (`GET /queues/{group}`); add them to `docs/api.md` | 3 |
| 8 | Sukruti | Write about 100 synthetic resolved tickets (problem + resolution), using an LLM to draft them and reviewing them by hand; save as `kb/resolved_tickets.json` | 4 |
| 9 | Juilee | Ticket detail page (fields, history, assignee) | 5, 7 contract |

## Wed Nov 4: Midweek sync (20 min)

| # | Who | Task | Depends on |
|---|---|---|---|
| 10 | All | Sync: blockers, check the critical path is on time | none |
| 11 | Thanzeel | Notification worker: consumes `ticket-events`, writes rows to `notifications`, logs each event; failing messages end up in the DLQ | 6 |
| 12 | Navaneeth | Call the publisher on create, assign, status change and comment; comments endpoints | 6 |
| 13 | Sukruti | Ingestion pipeline as a command (`python -m app.kb.ingest`): chunk, embed, store; safe to re-run; tests | 4, 8, Week 1 KB tables |
| 14 | Juilee | Status-change buttons (only the allowed transitions for the user's role) and comments thread UI | 3, 9 |

## Thu Nov 5

| # | Who | Task | Depends on |
|---|---|---|---|
| 15 | Thanzeel | AWS: EC2 instance (t3.medium or larger), security group, Docker installed, real SQS queues, IAM role; deploy by hand once | AWS access |
| 16 | Navaneeth | Audit log service: one function every change goes through; tests | 12 |
| 17 | Sukruti | Classification prompt v1: `classify(ticket)` returns category, priority, support group and confidence as JSON; tests with the LLM mocked; try it on 20 sample tickets | LLM key, 13 |
| 18 | Juilee | Role-based navigation (employee, agent and admin each see their own menu) | 5 |

## Fri Nov 6

| # | Who | Task | Depends on |
|---|---|---|---|
| 19 | Thanzeel | GitHub Actions deploy workflow: on merge to `main`, SSH to EC2, pull, `docker compose up -d`, run migrations | 15 |
| 20 | Navaneeth | `GET /notifications` and mark-as-read endpoints; bring API tests up to date | 11 |
| 21 | Sukruti | Start the labeled evaluation set: 30 tickets with the correct category, priority and group (`docs/eval/labeled_tickets.json`) | 17 |
| 22 | Juilee | Notifications bell using item 20; frontend tests for queue and detail pages | 20 |

## Sat Nov 7

| # | Who | Task |
|---|---|---|
| 23 | Everyone | Open and review PRs (pairs: Navaneeth ↔ Juilee, Sukruti ↔ Thanzeel). Everything for this week merged by Sat night |

## Sun Nov 8: Integration check on AWS

| # | Who | Task |
|---|---|---|
| 24 | Thanzeel | **Check on the AWS URL:** employee creates ticket → event appears in SQS → notification appears → agent assigns, resolves, closes → audit log has every step. File bugs for gaps |
| 25 | All | 30 min sync: show this week's work, confirm Week 3 issues, Sukruti shares the AI response format so Juilee can build the AI panel on Monday |

---

## Per-person order

**Thanzeel:** 1 → 2 → 6 → 10 → 11 → 15 → 19 → 23 → 24 → 25
**Navaneeth:** 3 → 7 → 10 → 12 → 16 → 20 → 23 → 25
**Sukruti:** 4 → 8 → 10 → 13 → 17 → 21 → 23 → 25
**Juilee:** 5 → 9 → 10 → 14 → 18 → 22 → 23 → 25
