# TicketSage

**AI-Powered Enterprise IT Service Management Platform**

CMPE 272 (Enterprise Software Platforms) final project by **Team Git Happens**, San José State University, Fall 2026.

> Final version (v1.0), presented on **December 1, 2026**. Live demo on AWS: https://ticketsage.duckdns.org (also at https://32-184-89-75.sslip.io). See the [project plan](docs/PLAN.md) for the timeline.

---

## Overview

Large organizations use IT service management (ITSM) platforms to handle employee incidents and service requests about accounts, applications, networks, devices and cloud resources. Traditional ticketing systems make employees pick categories and support teams by hand, and engineers keep re-solving problems that are already documented.

TicketSage combines a structured enterprise ticket workflow with generative AI:

- Employees submit incidents and service requests through a web portal.
- An AI service **classifies** each ticket (category, priority, support group) and suggests a **resolution grounded in the company knowledge base** using Retrieval-Augmented Generation (RAG), with cited sources.
- Tickets that need people move through a **business-process workflow** (assignment, escalation, approval, resolution, closure).
- Ticket events are published to a **message queue** so that notification, SLA and analytics services can react on their own.
- Every AI suggestion and human decision is **audited**, so AI augments support engineers without replacing their judgment.

## Features

### Core

- **Role-based access:** separate views and permissions for employees, support agents and admins
- **Ticket management:** incidents and service requests with description, category, priority, status, requester, assigned group and SLA target; comments; full lifecycle (New → Assigned → In Progress → Resolved → Closed, plus Escalated)
- **AI triage:** suggested category, priority and support group with a confidence score; agents accept or override
- **Knowledge base + RAG:** semantic search over IT guides, policies and past resolved tickets; suggested fixes cite their sources
- **Asynchronous events:** `TicketCreated`, `TicketAssigned`, `SLAWarning`, `TicketResolved` and more, delivered through Amazon SQS to independent workers
- **SLA tracking:** due times by priority, with warnings and breach alerts
- **Audit log:** every status change and AI action, including model, sources and the human decision
- **Agent queue and admin dashboard:** queues by support group; metrics on volume, SLA breaches and AI acceptance rate
- **Cloud deployment** with CI/CD and health checks

### Extras (built)

- BPMN approval workflow for service requests, on Operaton (the open-source continuation of Camunda 7)
- Self-service deflection: AI answers shown before a ticket is submitted
- Duplicate and related ticket detection
- AI guardrails: confidence thresholds, "not enough information" answers, prompt-injection filtering
- Feedback loop on AI suggestions (thumbs up/down); resolved tickets added to the knowledge base
- Grafana dashboard with live metrics (Prometheus scrapes the API and workers); runs locally, not on AWS
- Resilience: SQS retries with dead-letter queues (3 receives) for the notification and AI workers

## Architecture

```
 React web app ──REST──▶ FastAPI backend ──▶ PostgreSQL + pgvector
                              │    │            (tickets, users, audit, KB embeddings)
                              │    └──▶ LLM API (classification + RAG answers)
                              │
                              ├──▶ Operaton / Camunda 7 (BPMN approval workflows)
                              │
                              └──▶ Amazon SNS → SQS ──▶ Workers: notifications · AI triage · workflow
                                                       │
                              Prometheus + Grafana ◀───┘ (metrics, health, dashboards)
```

The full write-up of the architecture, the AWS deployment, CI/CD and observability is in [docs/architecture.md](docs/architecture.md).

## Database

TicketSage uses **PostgreSQL 16 with pgvector**: one database for tickets, users, SLA policies, audit records and the knowledge-base embeddings used for semantic search.

| Area | Tables |
|---|---|
| Users and access | `users`, `support_groups` |
| Tickets | `tickets`, `ticket_comments`, `ticket_status_history`, `sla_policies` |
| AI and audit | `ai_suggestions`, `audit_log` |
| Knowledge base | `kb_documents`, `kb_chunks` (with `vector` embeddings) |
| Events and workflow | `notifications`, `workflow_instances` |

- **Local:** runs as a Docker Compose service (`pgvector/pgvector:pg16`).
- **AWS:** runs on the EC2 host with persistent storage and nightly backups (Amazon RDS is an option).
- **Migrations:** managed with Alembic in `backend/migrations/`; a seed command loads demo data.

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
| CI/CD | GitHub Actions |
| Cloud | AWS (EC2, SQS) |
| Observability | JSON logs with request IDs, Prometheus `/metrics`, Grafana (local) |
| Testing | pytest, Vitest, Playwright |

## Repository structure

```
ticketsage/
├── backend/            FastAPI app (API, models, services, AI, workers, tests)
├── frontend/           React app
├── workflows/          BPMN files (deployed to Operaton)
├── kb/                 Knowledge-base documents and seed data
├── infra/              Docker Compose, monitoring config, deploy scripts
├── docs/               Plan, architecture notes, test-result screenshots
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

This starts Postgres, LocalStack (SNS and SQS), the backend (http://localhost:8000, Swagger UI at `/docs`), Operaton (BPMN engine, http://localhost:8080), the notification, AI and workflow workers and the web app (http://localhost:5173). The web app calls the real backend. The first build takes a while because the backend image installs PyTorch for the embedding model.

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

`--demo` adds named personas and 24 realistic tickets across every status, support group and priority, with status history, comments, audit log entries and notifications. Times are relative to when the seed runs: four open tickets are past 80% of their SLA (the SLA monitor warns on its next run), one crosses 80% about six minutes later, and two have already breached. Re-running it does nothing if the demo tickets exist; `python seed.py --demo --reset` deletes and rebuilds only the demo tickets (numbers 5001 to 5024, such as `INC-5001` and `REQ-5003`) so the SLA timers start fresh, which is what to run right before a demo.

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

Current totals: 483 backend tests (5 LocalStack tests skip without LocalStack), 81 frontend tests and 3 Playwright tests, all passing in CI. Screenshots of passing test runs are in [`docs/test-results/`](docs/test-results/).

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
