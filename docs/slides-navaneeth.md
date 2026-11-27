# Navaneeth slides: database, API and workflow

These are slide-ready contents for the team deck. Use one architecture/schema image plus the short speaker notes.

## Slide 1 — One database for an auditable service desk

**Visual:** ER diagram from `docs/report-navaneeth.md`.

- PostgreSQL 16 + pgvector
- Tickets, users, groups, SLA policies and audit history in one transaction boundary
- AI suggestions preserve model, prompt version, confidence, citations and human decision
- Alembic migrations make local, CI and AWS schemas reproducible
- Knowledge-base chunks use 384-dimensional embeddings for RAG retrieval

**Speaker note:** “The database is more than a ticket table: it keeps the lifecycle, SLA evidence, AI decision history and audit trail together so an agent or administrator can reconstruct what happened.”

## Slide 2 — REST API with RBAC at the boundary

**Visual:** `React → FastAPI → PostgreSQL/SNS/SQS` flow.

- JWT login identifies the user and role
- Core REST resources: `/auth`, `/tickets`, `/comments`, `/queues`, `/audit`, `/notifications`
- Pydantic validation rejects invalid or oversized input before persistence
- Employees see their own tickets; agents work queues; admins see statistics and audit history
- Mutations write audit rows and publish typed events for asynchronous workers

**Speaker note:** “The UI hides actions that a role cannot use, but the backend enforces the same rules. A direct request from an employee to change status or assign a ticket receives 403.”

## Slide 3 — Lifecycle plus approval workflow

**Visual:** `new → assigned → in_progress → resolved → closed`, with `escalated` branch; service requests branch to Camunda approval.

- State transitions are explicit and tested
- Service requests use Camunda manager approval when available
- External-task worker performs fulfilment and closure
- Fallback state tracks approval in the API when Camunda is unavailable
- 24-hour unanswered approvals escalate and are audited
- `GET /tickets/{id}/workflow` exposes workflow state to the UI

**Speaker note:** “Camunda adds BPMN orchestration, but it is not allowed to take down ticket creation. The fallback state machine keeps the core lifecycle working and preserves an audit trail for the approval decision.”
