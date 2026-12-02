# Database, API and Workflow

## Database design

TicketSage uses PostgreSQL 16 with the pgvector extension. The relational schema keeps ticket operations, access control, SLA tracking, audit history and AI decisions in one transactional database. Alembic migrations define the schema reproducibly; the Docker Compose stacks (local and AWS) build the same tables with `seed.py` (`create_all`), so the AWS database has no Alembic version table.

```mermaid
erDiagram
    SUPPORT_GROUPS ||--o{ USERS : contains
    USERS ||--o{ TICKETS : requests
    USERS ||--o{ TICKETS : assigned
    SUPPORT_GROUPS ||--o{ TICKETS : routes
    TICKETS ||--o{ TICKET_COMMENTS : has
    TICKETS ||--o{ TICKET_STATUS_HISTORY : records
    TICKETS ||--o{ AUDIT_LOG : produces
    TICKETS ||--o{ AI_SUGGESTIONS : receives
    TICKETS ||--o{ NOTIFICATIONS : generates
    KB_DOCUMENTS ||--o{ KB_CHUNKS : contains
```

The `users` and `support_groups` tables provide role and routing data. `tickets` stores the incident or service request, its lifecycle status, assignee, group, priority and SLA deadline. `ticket_comments` and `ticket_status_history` preserve the conversation and lifecycle timeline. `sla_policies` converts priority into response and resolution targets. `audit_log` is append-only application history for human and AI actions. `ai_suggestions` stores the model, prompt version, confidence, cited sources and human decision. `kb_chunks` stores 384-dimensional embeddings used for semantic search.

The service-request workflow adds `workflow_status`, `workflow_instance_id` and `workflow_started_at` to the ticket. This keeps the application state inspectable even when the optional workflow engine is unavailable. (The engine runs as Operaton 2.2, the open-source continuation of Camunda 7 with the same REST API, because Camunda's images were removed from Docker Hub; PR #178.) Foreign keys and database check constraints protect ownership, valid roles, ticket types and lifecycle states.

## REST API design

The React client communicates with FastAPI over JSON REST endpoints. Authentication uses `POST /auth/login`, which returns a signed JWT, and `GET /auth/me`. The JWT carries the user id and role; dependencies enforce authentication and role requirements at the API boundary.

Core ticket operations are:

| Endpoint | Purpose | Authorization |
|---|---|---|
| `POST /tickets` | Create an incident or service request | Authenticated employee, agent or admin |
| `GET /tickets` | List the requester’s tickets or staff queue | Authenticated |
| `GET /tickets/{id}` | Read a ticket | Owner, agent or admin |
| `PATCH /tickets/{id}` | Update fields, assign and transition status | Owner for editable fields; agent/admin for assignment and lifecycle |
| `POST /tickets/{id}/comments` | Add a public or internal comment | Ticket participant/staff |
| `GET /tickets/queues/{group_id}` | Read a support-group queue | Agent/admin |
| `GET /tickets/stats` | Read dashboard counts | Admin |
| `GET /audit` | Filter the append-only audit trail | Admin |
| `GET /notifications` | Read in-app notifications | Authenticated user’s rows only |

Pydantic schemas validate sizes and enum values before data reaches the database. Invalid input returns `422`; unauthenticated calls return `401`; a valid user without the required role receives `403`; inaccessible tickets return `404` to avoid leaking their existence. Every mutation writes an audit entry and publishes a typed event to SNS/SQS. The full contract is in [`docs/api.md`](api.md), and FastAPI exposes the generated OpenAPI document.

## Workflow design

The normal ticket lifecycle is `new → assigned → in_progress → resolved → closed`, with `escalated` as the exception path. The transition service rejects invalid jumps and records both the previous and next state in `ticket_status_history`. Only agents and admins can transition or assign a ticket; employees can update their own request text but cannot move the workflow.

Service requests can start the Camunda `ticketsageApproval` process. The BPMN model contains a manager user task, an approval gateway, a rejection end, and external tasks for fulfilment and closure. The Python worker polls Camunda’s external-task API, performs the application-side state update, and acknowledges the task. The approval endpoint completes the manager task and writes the approval note to the audit log.

Camunda is intentionally not a single point of failure. If it cannot be reached when a service request is created, the ticket enters the tracked fallback workflow. The same API exposes `GET /tickets/{id}/workflow`; an unattended approval is flagged as escalated after 24 hours (status and workflow status become `escalated`) and produces a `workflow.escalated` audit event; nobody is reassigned. This preserves the core ticket lifecycle while still demonstrating BPMN orchestration when the workflow engine is available.

## Verification

Backend tests cover lifecycle transitions, role restrictions, ticket validation, SLA warnings and breaches, event publishing, notification rules, audit filtering, Camunda process decisions and external-task handling. CI runs Ruff and pytest against PostgreSQL/pgvector and publishes a backend coverage artifact. The frontend and Playwright suites verify role-based navigation, ticket lifecycle, notifications and the real-stack flow.
