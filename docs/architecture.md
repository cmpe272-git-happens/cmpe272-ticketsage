# TicketSage architecture, deployment, CI/CD and observability

This page describes how TicketSage is built and run, as of the final code on `main` (v1.0, Dec 2, 2026). It is written so the report can reuse its sections directly (report sections owned by Thanzeel, issue #81). Items marked **Not built** are not in the code and should be described as future work.

Related docs: [api.md](api.md) (REST API), [events.md](events.md) (event schema), [ai-api.md](ai-api.md) (AI suggestions contract), [data-classification.md](data-classification.md) (PII policy), [infra/aws/README.md](../infra/aws/README.md) (deployment guide).

---

## 1. Architecture

### 1.1 Overview

TicketSage is a small set of containers that share one PostgreSQL database and talk to each other over REST and a message queue. The same Docker Compose stack runs on a laptop and on AWS; only the queue endpoint, the web server and the secrets change.

```mermaid
flowchart LR
    user([Employee / Agent / Admin]) -->|HTTPS| web["Web app<br/>React + TypeScript"]
    web -->|"REST + JWT"| api["Backend API<br/>FastAPI"]
    api --> db[("PostgreSQL 16 + pgvector<br/>tickets, users, audit log,<br/>AI suggestions, KB embeddings")]
    api -->|"publish event once"| topic{{"SNS ticket-events"}}
    topic --> q[["SQS ticket-events<br/>(all events)"]]
    topic -->|"TicketCreated, TicketResolved"| aq[["SQS ai-events"]]
    q -->|"3 failed receives"| dlq[["ticket-events-dlq"]]
    aq -->|"3 failed receives"| adlq[["ai-events-dlq"]]
    q --> nw["Notification worker"]
    nw --> db
    aq --> ai["AI worker<br/>classify + RAG"]
    ai --> db
    ai -->|"masked text only"| llm["LLM API<br/>OpenAI or Claude"]
    sla["SLA monitor<br/>(run on demand)"] --> db
    sla -->|"SLAWarning / SLABreached"| topic
    api -->|"start / complete approval"| bpmn["Operaton<br/>BPMN engine"]
    cw["Workflow worker"] -->|"external tasks"| bpmn
    cw --> db
```

| Component | Technology | Responsibility | Code |
|---|---|---|---|
| Web app | React, TypeScript, Vite, Tailwind | Login, submit and track tickets (with self-service answers and duplicate warnings), My tickets and agent queue with search, sort and filters, ticket detail with the AI panel, Approvals and Audit log pages, admin dashboard, notifications bell; role-based menus | `frontend/` |
| Backend API | Python 3.12, FastAPI, SQLAlchemy 2, Alembic | Authentication, RBAC, tickets, comments, lifecycle rules, SLA due dates, approvals, audit log, stats, notifications, AI suggestions (read, accept, override, feedback), similar tickets, self-service answers | `backend/app/api/`, `backend/app/services/` |
| Database | PostgreSQL 16 with pgvector | Business data and knowledge-base embeddings in one database, no separate vector store | `backend/app/models/`, `backend/migrations/` |
| Messaging | Amazon SNS + SQS (LocalStack locally) | `ticket-events` SNS topic fanning out to the `ticket-events` and `ai-events` SQS queues, each with a dead-letter queue; decouples the API from slower consumers | `backend/app/events/`, `infra/localstack/` |
| Notification worker | Python, boto3 | Consumes events, writes in-app notifications, ignores duplicates | `backend/app/workers/notifications.py` |
| SLA monitor | Python | Publishes one `SLAWarning` at 80% of a ticket's SLA and one `SLABreached` at 100%, for the triage and the resolution target. Has no scheduled runner (called on demand) | `backend/app/workers/sla_monitor.py` |
| AI worker | Python, sentence-transformers, OpenAI or Claude | Consumes `TicketCreated` from `ai-events`: classification (category, priority, group, confidence) and RAG answers with cited KB sources, behind a provider interface; prompt-injection filter; ticket embeddings for duplicate detection | `backend/app/workers/ai.py`, `backend/app/ai/` |
| Workflow engine and worker | Operaton 2.2 (Camunda 7 fork), Python | BPMN approval process for service requests (`workflows/ticketsage-approval.bpmn`); the worker handles the fulfil and close external tasks and flags approvals left for 24 hours as escalated | `backend/app/workflows/`, `backend/app/workers/camunda.py` |
| Knowledge base | Markdown docs + pgvector | 100 IT guides, policies and runbooks plus 100 resolved tickets, chunked by section and embedded with `all-MiniLM-L6-v2` (384 dimensions) | `kb/`, `backend/app/kb/` |

### 1.2 Request flow: creating a ticket

1. The employee submits the New Ticket form. The web app calls `POST /tickets` with a JWT bearer token.
2. The API checks the token and role, saves the ticket, sets `sla_due_at` from the `sla_policies` table for its priority, numbers it (`INC-…` or `REQ-…`), writes a `ticket.created` row to `audit_log` and commits.
3. **After** the commit, the API publishes a `TicketCreated` event to the SNS topic, which copies it to both queues. If SNS/SQS is down, the API still returns `201`: the database is the source of truth, and the events only drive side effects. A service request also starts the BPMN approval process in Operaton (or the in-app fallback if the engine is down).
4. The notification worker receives the event and writes a notification ("We received your ticket …"); the web app's bell shows it. In parallel the AI worker classifies the ticket and writes a suggested fix with cited sources, which the AI panel shows to agents.
5. Agents see the ticket in the queue (the web app sorts it by SLA urgency), accept or override the AI suggestion, and move it through the lifecycle with `PATCH /tickets/{id}`. Each change writes `ticket_status_history` and `audit_log` rows and publishes another event.

### 1.3 Ticket lifecycle and RBAC

The lifecycle is a state machine in `backend/app/services/tickets.py`; an invalid transition returns `409 Conflict`.

```
new ──▶ assigned ──▶ in_progress ──▶ resolved ──▶ closed
 │          │             │             │
 │          ▼             ▼             └──▶ in_progress (reopen)
 └──────▶ escalated ──▶ assigned / in_progress
```

| Role | Can do |
|---|---|
| `employee` | Create tickets, see and comment on their own tickets (never internal notes), edit only the title and description, read their notifications |
| `agent` | Everything an employee can, plus see all tickets and group queues, triage (category, priority, group), assign, change status, act on AI suggestions, write internal notes |
| `admin` | Everything an agent can, plus the dashboard (`GET /tickets/stats`), the audit log (`GET /audit`) and approving or rejecting service requests |

Passwords are hashed; login returns a signed JWT (`sub`, `role`, `exp`). Every endpoint checks the role from the token (`require_roles`), and tickets an employee does not own return `404` so their existence is not leaked.

### 1.4 Asynchronous events

Every ticket change publishes one JSON event with a shared envelope (`event_id`, `event_type`, `schema_version`, `occurred_at`, `ticket_id`, `actor_id`, `data`). Event types: `TicketCreated`, `TicketAssigned`, `TicketStatusChanged`, `CommentAdded`, `SLAWarning`, `SLABreached`, `TicketResolved`, `TicketClosed`. The full schema is in [events.md](events.md).

Reliability rules:

- **Publish after commit**, so consumers never see a change that was rolled back.
- **Retries:** the publisher retries throttling and connection errors up to 3 attempts with exponential backoff (0.2 s, 0.4 s); permanent errors fail at once.
- **At-least-once delivery, idempotent consumer:** the notifications table has a unique `(event_id, user_id)` key, so a redelivered message never notifies the same person twice.
- **Fan-out:** the API publishes once to SNS; each worker has its own SQS queue (`ai-events` only gets `TicketCreated` and `TicketResolved`, through a subscription filter), so workers never take each other's messages.
- **Dead-letter queues:** a message received 3 times without being deleted (for example, a poison message the worker keeps failing on) moves to that queue's DLQ (`ticket-events-dlq` or `ai-events-dlq`), where it is kept for 14 days for inspection.

### 1.5 AI and RAG

The AI code follows the pattern "the AI suggests, a human decides":

1. **Masking first.** `mask_pii()` removes secrets (passwords, keys, card numbers), emails, phone numbers and the requester's name before any text reaches the LLM, the KB or logs. The LLM interface accepts only the `MaskedText` type, so unmasked text cannot be sent by mistake.
2. **Classification.** `classify()` asks the LLM for category, priority, support group and a confidence score, validated against the shared taxonomy (`backend/app/taxonomy.py`).
3. **Retrieval-augmented answer.** `suggest_resolution()` embeds the ticket, searches the KB with pgvector (filtered by the user's role, so employees never retrieve internal runbooks), keeps the best-scoring documents, and asks the LLM to answer **only** from them and list the document ids it used. An answer that cites a document it was not given is rejected and retried once. If nothing relevant is found, the LLM is not called and the suggestion is marked `needs_review` with reason `no_relevant_sources`.
4. **Storage and review.** Results are saved in `ai_suggestions` and read by the AI panel through `GET /tickets/{id}/ai-suggestion`. Low confidence or missing sources set `needs_review`, so the agent is told to check before trusting it.
5. **Providers.** Claude and OpenAI adapters sit behind one `LLM` interface (`backend/app/ai/llm/`), chosen by configuration; tests use a fake LLM, so CI needs no API key.

6. **Guardrails and extras.** Ticket text that tries to instruct the model is not sent to the LLM (`possible_prompt_injection`); agents accept or override every suggestion and rate it Helpful / Not helpful; the same KB answers employees through self-service on the New ticket form (public documents only); ticket embeddings flag likely duplicates. The evaluation is in [eval/README.md](eval/README.md).

**Not built:** adding newly resolved tickets to the KB automatically (the AI worker receives `TicketResolved` but does nothing with it yet; the KB holds 100 past resolved tickets from `kb/resolved_tickets.json`).

### 1.6 Data model

One PostgreSQL database. The schema is in Alembic migrations (`backend/migrations/versions/`, 10 revisions); the Compose stacks, locally and on AWS, create it with `seed.py` (`create_all`) instead:

| Area | Tables |
|---|---|
| Users and access | `users`, `support_groups` |
| Tickets | `tickets`, `ticket_comments`, `ticket_status_history`, `sla_policies` |
| AI and audit | `ai_suggestions`, `ai_feedback`, `self_service_events`, `audit_log` |
| Knowledge base and similarity | `kb_documents`, `kb_chunks` (`vector(384)` with an HNSW index), `ticket_embeddings` |
| Events | `notifications` |

The approval workflow's state (`workflow_status`, `workflow_instance_id`, `workflow_started_at`) and the triage SLA (`triage_due_at` and flags) are columns on `tickets`.

---

## 2. Deployment

### 2.1 Local development

One command starts the whole stack (`infra/docker-compose.yml`): Postgres with pgvector, LocalStack (SNS and SQS, with the topic and queues created at startup), Operaton, the backend with hot reload, the notification, AI and workflow workers and the Vite dev server. Prometheus and Grafana start only with `--profile observability`. Settings come from `.env.example` with optional overrides in `.env`, so a fresh clone starts without any setup. `python seed.py --demo` loads demo users and tickets (see the README).

### 2.2 AWS

The demo runs on AWS in **us-west-2**, created by one CloudFormation template (`infra/aws/ticketsage.yaml`) so the environment is reproducible ("infrastructure as code").

```
Browser ──HTTPS──▶ Caddy (frontend container, ports 80/443)
                     ├─ /        static React build
                     └─ /api/*   ──▶ backend:8000 (FastAPI) ──▶ db (Postgres + pgvector, EBS)
                                        │
                                        └──▶ SNS ticket-events ──▶ SQS ticket-events ──▶ notification-worker
                                                               └─▶ SQS ai-events     ──▶ ai-worker
                     operaton ◀── camunda-worker        (each queue has a DLQ)
```

| Resource | Choice and reason |
|---|---|
| Compute | One EC2 `m7i-flex.large` (2 vCPU, 8 GiB), Amazon Linux 2023, 30 GB gp3. The same Compose stack as local, plus a production override file (`infra/docker-compose.aws.yml`). Chosen over ECS/EKS for cost and simplicity at this scale |
| Web server and TLS | Caddy serves the static React build and proxies `/api/*` to the backend, with automatic Let's Encrypt certificates for `ticketsage.duckdns.org` and the `sslip.io` fallback hostname. Same-origin API, so no CORS in production |
| Messaging | Real Amazon SNS topic `ticket-events` and SQS queues `ticket-events`, `ai-events` and their DLQs, with the same settings as LocalStack (30 s visibility timeout, DLQ after 3 receives, 14-day retention) |
| Identity | An IAM instance role allows only publishing to the topic, the app's queues, the backup bucket and Session Manager. **No AWS access keys exist anywhere**; boto3 picks up the role automatically |
| Network | Security group opens only 80 and 443; shell access is through AWS Systems Manager Session Manager, not SSH. An Elastic IP keeps the URL stable across stop/start |
| Database | Postgres container on the instance's EBS volume (not published on the host), built by `seed.py` with `create_all` (no Alembic version table). Nightly `pg_dump` to a private, encrypted S3 bucket at 03:00 UTC, kept 14 days (`infra/aws/backup-db.sh`). Amazon RDS for PostgreSQL (which supports pgvector) is the upgrade path |
| Secrets | `POSTGRES_PASSWORD` and `JWT_SECRET` are generated on the server into `.env`, never committed |
| Code delivery | The instance pulls the private repo with a read-only deploy key; `infra/aws/deploy.sh` rebuilds the changed containers (run automatically by the Deploy workflow, section 3.3) |
| Observability | JSON logs through `docker compose logs`; Prometheus and Grafana are not run on AWS, and Caddy returns 404 for `/api/metrics` |

The step-by-step guide is [infra/aws/README.md](../infra/aws/README.md).

---

## 3. CI/CD

### 3.1 Continuous integration

GitHub Actions (`.github/workflows/ci.yml`) runs on every pull request and every push to `main`; a newer push cancels the older run on the same branch.

| Job | Steps |
|---|---|
| Backend (ruff + pytest) | Python 3.12; `ruff check` (lint) and `ruff format --check`; `pytest` against a real Postgres 16 + pgvector service container, so migrations, vector search and SQL run as in production. LLM calls use a fake provider and SQS uses moto, so CI needs no secrets |
| Frontend (lint + typecheck + Vitest + build) | Node 22; oxlint, `tsc` type check, Vitest + Testing Library tests, production build |
| End-to-end (Playwright) | Chromium against the mock API; uploads the Playwright report when a test fails |

The backend job also measures coverage with pytest-cov and uploads `coverage.xml` as the `backend-coverage` artifact. On the final `main` ([CI run #220](https://github.com/cmpe272-git-happens/cmpe272-ticketsage/actions/runs/46801363322)): 508 backend tests passed (5 LocalStack tests skipped), 88% coverage; 88 frontend tests; 5 Playwright tests.

### 3.2 Development workflow

- Each task is a GitHub issue (one per task in `docs/WEEK1.md` to `WEEK5.md`, labelled by week and type).
- Work happens on `feature/<topic>` branches; pull requests to `main` reference the issue (`Closes #N`) and need a teammate's review and green CI before merging.
- Commits are small and descriptive; secrets live only in `.env` files and GitHub secrets.

### 3.3 Continuous delivery

When CI passes on `main`, the **Deploy** workflow (`.github/workflows/deploy.yml`) deploys that commit to the EC2 instance. It signs in to AWS with GitHub's short-lived OIDC token, as an IAM role that trusts only this repository's `main` branch and may only send commands to the instance, so no AWS keys or SSH keys are stored anywhere. Through Session Manager it runs `infra/aws/deploy.sh`, which fast-forwards the checkout, rebuilds and restarts the changed containers, waits for the backend health check, creates any new tables and re-ingests the knowledge base when `kb/` changed; the workflow then checks `/api/health` on the public URL. Setup and details: [infra/aws/README.md](../infra/aws/README.md), section 4.

Branch protection on `main` is not available on the organization's free plan for a private repository, so the review rule is a team agreement rather than an enforced setting.

---

## 4. Observability and resilience

| Signal | What exists | Where |
|---|---|---|
| Health check | `GET /health` returns `{"status": "ok", "database": "ok"}` or `503` with `"degraded"` when the database is unreachable. Docker Compose health checks gate service start-up on it (backend, db, LocalStack, frontend) | `backend/app/api/health.py`, `infra/docker-compose.yml` |
| Metrics | `GET /metrics` on the API serves Prometheus metrics: requests by method, route template and status, request latency, tickets created, events published or failed, LLM calls by task and outcome, LLM latency and tokens. The AI and notification workers serve the LLM and message counters on their own port (`WORKER_METRICS_PORT`, 9101 and 9102 in Compose). Labels never hold ids or text. On AWS, Caddy hides `/api/metrics` from the internet; Prometheus scrapes inside Docker | `backend/app/metrics.py`, `backend/app/api/metrics.py` |
| Logs | Every service, uvicorn included, logs to stdout as one JSON object per line (`ts`, `level`, `logger`, `message`, plus fields such as `route`, `status`, `duration_ms`). Each API request gets an `X-Request-ID` (kept from the caller if it is safe, otherwise generated), returned in the response and added to every log line of that request. `LOG_FORMAT=text` switches to plain lines. The worker logs every handled event and how many notifications it wrote; AI calls log the result, model, token counts and latency, never the ticket text | `backend/app/logging_config.py`, `backend/app/main.py`, `backend/app/workers/`, `backend/app/ai/` |
| Audit trail | Every ticket creation, assignment, status change, comment, AI suggestion and decision, and workflow step (started, approved, rejected, escalated) writes an `audit_log` row with actor, action and details, so any decision can be traced to a person (or to the system). Admins browse it on the **Audit log** page | `backend/app/services/tickets.py`, `backend/app/api/audit.py` |
| SLA events | The SLA monitor turns due dates into `SLAWarning` and `SLABreached` events and flags; the admin dashboard counts breaches | `backend/app/workers/sla_monitor.py`, `GET /tickets/stats` |
| Dashboards | Prometheus + Grafana (**TicketSage overview**) under the Compose `observability` profile, local only | `infra/observability/` |
| Queue health | The DLQ isolates messages that keep failing; its depth is the main signal that a consumer is broken | SQS console or `awslocal sqs get-queue-attributes` |
| Backups | Nightly database dumps to S3 with 14-day retention | `infra/aws/backup-db.sh` |

Resilience behaviour shown in the live demo: stop the notification worker, create tickets (the API keeps working and events wait in SQS), restart it, and it catches up; a message that fails 3 times lands in the DLQ instead of blocking the queue. The AI worker also sweeps every 60 s for recent tickets that have no finished suggestion, in case publishing an event failed. If Operaton is down when a service request is filed, the app tracks the approval itself. Services use `restart: unless-stopped` on AWS.

Follow a request through the logs: `docker compose -f infra/docker-compose.yml logs backend | grep <request id>`. Read the metrics with `curl localhost:8000/metrics | grep ticketsage_`.

**Not built:** a scheduled runner for the SLA monitor (today `monitor_slas()` and `monitor_triage()` are called on demand), a Grafana deployment on AWS, and an SQS queue-depth panel.

---

## 5. Enterprise concepts at a glance

| Concept | Where it shows up |
|---|---|
| REST API with OpenAPI docs | FastAPI, Swagger UI at `/docs` (`/api/docs` on AWS) |
| Business-process workflow | Ticket lifecycle state machine with role rules and SLA timers; BPMN approval process for service requests on Operaton (Camunda 7 compatible) |
| Asynchronous messaging | SNS → SQS fan-out with retries, idempotent consumers and dead-letter queues |
| AI with retrieval (RAG) | pgvector semantic search, grounded answers with cited sources, confidence-based human review |
| Security and RBAC | JWT, role checks on every endpoint, PII masking before the LLM, no cloud keys, least-privilege IAM |
| Auditability | `audit_log` and `ticket_status_history` for every change |
| Cloud deployment and IaC | CloudFormation stack on AWS with HTTPS, backups and Session Manager access |
| CI/CD | GitHub Actions lint, type check, tests against real Postgres, Playwright, build; automatic deploy to AWS after green CI on `main` |
| Observability | JSON logs with request ids, Prometheus metrics, Grafana dashboard (local), health checks |
