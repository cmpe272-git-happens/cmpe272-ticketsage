# TicketSage

**AI-Powered Enterprise IT Service Management Platform**

CMPE 272 (Enterprise Software Platforms) final project by **Team Git Happens**, San José State University, Fall 2026.

> Final version (v1.0), presented on **December 1, 2026**. Live demo on AWS: https://ticketsage.duckdns.org (fallback: https://32-184-89-75.sslip.io), with the API docs at https://ticketsage.duckdns.org/api/docs. Demo accounts are listed under [Load demo data](#load-demo-data-and-the-knowledge-base). See the [project plan](docs/PLAN.md) for the timeline and [docs/README.md](docs/README.md) for a guide to the documentation.

---

## Overview

Large organizations use IT service management (ITSM) platforms to handle employee incidents and service requests about accounts, applications, networks, devices and cloud resources. Traditional ticketing systems make employees pick categories and support teams by hand, and engineers keep re-solving problems that are already documented.

TicketSage combines a structured enterprise ticket workflow with generative AI:

- Employees submit incidents and service requests through a web portal.
- An AI service **classifies** each ticket (category, priority, support group) and suggests a **resolution grounded in the company knowledge base** using Retrieval-Augmented Generation (RAG), with cited sources.
- Tickets that need people move through a **business-process workflow** (assignment, escalation, approval, resolution, closure).
- Ticket events are published to a **message bus** (Amazon SNS fanning out to SQS queues) so that the notification and AI workers react on their own.
- Every AI suggestion and human decision is **audited**, so AI augments support engineers without replacing their judgment.

## Features

### Core

- **Role-based access:** separate views and permissions for employees, support agents and admins (enforced in the API; employees can't see other people's tickets or internal notes, and can't change category or priority)
- **Ticket management:** incidents and service requests with description, category, priority, status, requester, assigned group and SLA target; comments; full lifecycle (New → Assigned → In Progress → Resolved → Closed, plus Escalated)
- **AI triage:** suggested category, priority and support group with a confidence score; agents accept or override
- **Knowledge base + RAG:** semantic search over IT guides, policies and past resolved tickets; suggested fixes cite their sources
- **Asynchronous events:** `TicketCreated`, `TicketAssigned`, `TicketStatusChanged`, `CommentAdded`, `SLAWarning`, `SLABreached`, `TicketResolved` and `TicketClosed`, published once to an Amazon SNS topic that fans out to one SQS queue per worker (notifications and AI), each with a dead-letter queue
- **SLA tracking:** a triage (response) target and a resolution target per priority (critical 15 min / 2 h, high 1 h / 8 h, medium 4 h / 24 h, low 8 h / 72 h), with SLA badges in the queue and `SLAWarning` / `SLABreached` events from the SLA monitor
- **Audit log:** every status change and AI action, including model, sources and the human decision, with an admin **Audit log** page filterable by ticket and person
- **Agent queue and admin dashboard:** queues by support group with search, filters and sortable columns (most urgent SLA first by default); My tickets with sort and filter; dashboard metrics on volume, SLA breaches, AI acceptance rate and self-service deflection
- **Cloud deployment** with CI/CD and health checks

### Extras (built)

- BPMN approval workflow for service requests, on Operaton (the open-source continuation of Camunda 7), with an **Approvals** page for managers. If the engine is down, the app tracks the approval itself. An approval left unattended for 24 hours is flagged as escalated and written to the audit log (nobody is reassigned)
- Self-service deflection: AI answers shown before a ticket is submitted
- Duplicate and related ticket detection
- AI guardrails: confidence thresholds, "not enough information" answers, prompt-injection filtering
- Feedback on AI suggestions (Helpful / Not helpful); 100 past resolved tickets are part of the knowledge base
- Grafana dashboard with live metrics (Prometheus scrapes the API and workers); runs locally under the Compose `observability` profile, not on AWS
- Resilience: SQS retries with dead-letter queues (3 receives) for the notification and AI workers

## Architecture

```
 React web app ──REST──▶ FastAPI backend ──▶ PostgreSQL + pgvector
                              │    │            (tickets, users, audit, KB embeddings)
                              │    └──▶ LLM API (classification + RAG answers)
                              │
                              ├──▶ Operaton (BPMN service-request approval) ◀── workflow worker
                              │
                              └──▶ Amazon SNS ──▶ SQS ticket-events ──▶ notification worker
                                              └─▶ SQS ai-events     ──▶ AI triage worker
                                                  (each queue has a dead-letter queue)

 Prometheus + Grafana scrape /metrics from the API and workers (local only, Compose profile)
```

The full write-up of the architecture, the AWS deployment, CI/CD and observability is in [docs/architecture.md](docs/architecture.md).

## Database

TicketSage uses **PostgreSQL 16 with pgvector**: one database for tickets, users, SLA policies, audit records and the knowledge-base embeddings used for semantic search.

| Area | Tables |
|---|---|
| Users and access | `users`, `support_groups` |
| Tickets | `tickets`, `ticket_comments`, `ticket_status_history`, `sla_policies` |
| AI and audit | `ai_suggestions`, `ai_feedback`, `self_service_events`, `audit_log` |
| Knowledge base and similarity | `kb_documents`, `kb_chunks`, `ticket_embeddings` (`vector(384)` embeddings) |
| Notifications | `notifications` |

Service-request workflow state (`workflow_status`, `workflow_instance_id`, `workflow_started_at`) is stored on `tickets`.

- **Local:** runs as a Docker Compose service (`pgvector/pgvector:pg16`).
- **AWS:** runs as a container on the EC2 host, on its EBS volume, with nightly `pg_dump` backups to S3 (Amazon RDS is the upgrade path).
- **Schema:** Alembic migrations in `backend/migrations/` (10 revisions). The Compose stacks, locally and on AWS, build the tables with `seed.py` (SQLAlchemy `create_all`) instead, so the AWS database has no Alembic version table; don't run `alembic upgrade head` there without stamping it first.

The full table design is in [docs/PLAN.md](docs/PLAN.md#database-design).

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, SQLAlchemy, Alembic |
| Database | PostgreSQL 16 with pgvector |
| Workflow | Operaton 2.2 (Camunda 7 compatible BPMN engine) |
| Messaging | Amazon SNS + SQS (LocalStack for local development) |
| AI | OpenAI or Anthropic LLM API (OpenAI on the AWS demo), sentence-transformers (embeddings) |
| Auth | JWT with role-based access control |
| CI/CD | GitHub Actions (CI on every PR; deploy to AWS through OIDC and Session Manager after green CI on `main`) |
| Cloud | AWS (EC2, SNS, SQS, S3, IAM, CloudFormation), Caddy with Let's Encrypt HTTPS |
| Observability | JSON logs with request IDs, Prometheus `/metrics` (not public on AWS), Grafana (local) |
| Testing | pytest, Vitest, Playwright |

## Repository structure

```
ticketsage/
├── backend/            FastAPI app (API, models, services, AI, workers, tests)
├── frontend/           React app
├── workflows/          BPMN files (deployed to Operaton)
├── kb/                 Knowledge-base documents and seed data
├── infra/              Docker Compose, monitoring config, deploy scripts
├── docs/               Architecture, API and event contracts, AI evaluation, test results, plans (see docs/README.md)
├── security-audit/     Architecture write-up, threat model and endpoint inventory from the security review
└── .github/workflows/  CI/CD pipelines
```

## Getting started

### Prerequisites

- Docker and Docker Compose
- Python 3.12+ and Node.js 22.22+ (only for running services outside Docker)
- Optional: an OpenAI or Anthropic API key. Without one, `LLM_PROVIDER=fake` (the default in `.env.example`) gives canned AI answers, so everything runs offline and free.

### Run locally

```bash
git clone https://github.com/cmpe272-git-happens/cmpe272-ticketsage.git
cd cmpe272-ticketsage
cp .env.example .env        # optional: set LLM_PROVIDER and an API key
docker compose -f infra/docker-compose.yml up --build
```

This starts Postgres, LocalStack (SNS and SQS), the backend (http://localhost:8000, Swagger UI at `/docs`), Operaton (BPMN engine, http://localhost:8080), the notification, AI and workflow (Operaton external-task) workers and the web app (http://localhost:5173). The web app calls the real backend. The first build takes a while because the backend image installs PyTorch for the embedding model.

Then load the accounts, demo tickets and knowledge base (next section; `seed.py` also creates any missing tables, so Compose needs no separate migration step) and sign in, for example as `priya.patel@ticketsage.local` (employee), `sam.rivera@ticketsage.local` (agent) or `morgan.blake@ticketsage.local` (admin), password `ticketsage`.

To run the frontend outside Docker instead:

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

See [frontend/README.md](frontend/README.md) for scripts, and for the in-browser mock API that lets you work on the UI without a backend.

### Load demo data and the knowledge base

With the stack running, seed the support groups, SLA policies, test accounts and the demo data, then load the knowledge base the AI searches:

```bash
docker compose -f infra/docker-compose.yml exec backend python seed.py --demo
docker compose -f infra/docker-compose.yml exec backend python -m app.kb.ingest --prune
```

The ingest embeds the 100 articles and 100 resolved tickets in [`kb/`](kb/) (about half a minute; the first run also downloads the embedding model). Without it, AI suggestions and self-service answers have no sources to cite. Re-running it only re-embeds files that changed, and `--prune` removes documents whose files were deleted.

`--demo` adds named personas and 24 realistic tickets across every status, support group and priority, with status history, comments, audit log entries and notifications. Times are relative to when the seed runs: four open tickets are past 80% of their SLA, one crosses 80% about six minutes later, and two have already breached. Re-running it does nothing if the demo tickets exist; `python seed.py --demo --reset` deletes and rebuilds only the demo tickets (numbers 5001 to 5024, such as `INC-5001` and `REQ-5003`) so the SLA timers start fresh, which is what to run right before a demo.

All accounts use the password `ticketsage`:

| Persona | Email | Role |
|---|---|---|
| Priya Patel, Marcus Chen, Elena Rossi | `priya.patel@`, `marcus.chen@`, `elena.rossi@ticketsage.local` | Employees |
| Sam Rivera (Network Ops), Aisha Khan (Service Desk), Diego Morales (Cloud), Jordan Lee (Identity & Access) | `sam.rivera@`, `aisha.khan@`, `diego.morales@`, `jordan.lee@ticketsage.local` | Agents |
| Morgan Blake (IT manager) | `morgan.blake@ticketsage.local` | Admin |

The numbered test accounts (`employee1..3`, `agent1..3`, `admin1..3`) are always created too.

The step-by-step demo (presenters, timing, exact clicks and inputs) is in [docs/demo-script.md](docs/demo-script.md).

### Metrics dashboard (Prometheus + Grafana)

Prometheus and Grafana are in the same Compose file behind the `observability` profile, so they start only when asked (and never on AWS):

```bash
docker compose -f infra/docker-compose.yml --profile observability up --build
```

Grafana opens on the **TicketSage overview** dashboard at http://localhost:3000 (no sign-in needed to view; `admin` / `admin` to edit). It shows tickets created, API traffic and latency, AI triage (LLM) latency, calls and tokens, events published, and worker messages handled or failed. Prometheus is at http://localhost:9090. The config is in [`infra/observability/`](infra/observability/README.md).

### Deploy to AWS

One CloudFormation stack creates the EC2 instance, the SQS queues and an IAM role, and the same Compose stack runs on it behind Caddy with HTTPS. See [infra/aws/README.md](infra/aws/README.md). After CI passes on `main`, GitHub Actions deploys it to the instance automatically (section 4 there).

To run the backend outside Docker against an empty database, run the migrations first, from `backend/`: `alembic upgrade head`, then `python seed.py --demo` and the ingest above.

### Run tests

```bash
# Backend (the database tests need Postgres, e.g. the Compose db service; they skip without it)
cd backend && pytest

# Frontend
cd frontend && npm test
```

Playwright end-to-end tests: `cd frontend && npm run e2e` (they run against the mock API).

Current totals on `main` ([CI run #220](https://github.com/cmpe272-git-happens/cmpe272-ticketsage/actions/runs/46801363322), Dec 2, 2026): **508 backend tests** passed (5 LocalStack tests skip without LocalStack) with **88% line coverage**, **88 frontend tests** and **5 Playwright tests**. Screenshots and details are in [`docs/test-results/`](docs/test-results/), and the AI evaluation is in [`docs/eval/`](docs/eval/README.md).

## Known limitations

- The SLA monitor (`backend/app/workers/sla_monitor.py`) has no scheduled runner: it raises `SLAWarning` / `SLABreached` when called, so live SLA notifications don't appear on their own. The queue's SLA badges are computed from the due times and always show; the dashboard's breach count reads the `sla_breached` flag, which only the monitor (or the demo seed) sets.
- Resolved tickets are not yet added to the knowledge base automatically; the AI worker receives `TicketResolved` but does nothing with it.
- Prometheus and Grafana run only locally; on AWS, `/metrics` is blocked at the proxy.
- The AWS database is built with `create_all`, not Alembic (see [Database](#database)).
- The Approvals page decides the workflow; after approval, the agent still moves the ticket through its lifecycle by hand.

## Team

| Member | Role |
|---|---|
| **Thanzeel Hassan** | Team lead; platform, DevOps, messaging and observability |
| **Navaneeth Puklath** | Backend core, database, RBAC, SLA, audit log and workflow engine |
| **Sukruti Shah** | AI, knowledge base and RAG |
| **Juilee Giramkar** | Frontend and UX |

## Project plan

The timeline, task split, feature scope and rubric mapping are in [docs/PLAN.md](docs/PLAN.md).

## License

Academic project for CMPE 272 at San José State University.
