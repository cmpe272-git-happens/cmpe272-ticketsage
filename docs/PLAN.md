# TicketSage: Plan of Action (Oct 27 to Dec 1, 2026)

> **Historical plan.** Written at the start of the project and kept as it was. What was actually built is described in the [README](../README.md) and [architecture.md](architecture.md); the main differences are listed in [docs/README.md](README.md).

**Team Git Happens** · CMPE 272 Final Project · AI-Powered Enterprise IT Service Management Platform

| | |
|---|---|
| Team lead | Thanzeel Hassan |
| Members | Navaneeth Puklath, Sukruti Shah, Juilee Giramkar |
| Final presentation and submission | **Tue Dec 1, 2026, 11:59 pm** (late penalty is 1 point per day) |
| Repo | https://github.com/cmpe272-git-happens/ticketsage |

> The abstract's milestone table ends with "Dec 1–7: final testing and docs". The real deadline is Dec 1, so this plan pulls everything forward by a week and adds a feature freeze on **Sun Nov 22**. Thanksgiving is Thu Nov 26, so that week is kept light and reserved for polish, the report, slides and the demo video.

---

## 1. What we are graded on (33 points) and how we earn each point

| Rubric item | Pts | What earns it | Owner | Done by |
|---|---|---|---|---|
| **Report (Word)**: content and relevance | 1 | Goals, methodology, architecture, outcomes, enterprise relevance | Juilee (lead), all write sections | Nov 29 |
| Report: clarity and writing | 1 | One editor pass for tone and grammar | Thanzeel (final edit) | Nov 30 |
| Report: formatting and citations | 1 | Canvas template, table of contents, IEEE-style references | Juilee | Nov 30 |
| **Slides (PPT)**: design and organization | 1 | Architecture diagram, screenshots, consistent template | Sukruti (lead) | Nov 28 |
| Slides: content coverage | 1 | Goals, implementation, outcomes, metrics | Sukruti, all | Nov 28 |
| Slides: delivery | 1 | Two full timed rehearsals | Everyone | Nov 29 to 30 |
| **Live demo**: core features working | 4 | Every item in section 3 "Core" works end to end on the deployed app | Everyone | Nov 22 |
| Demo: extra or innovative features | 2 | At least 3 items from "Extras", called out explicitly in the demo | Per feature owner | Nov 22 |
| Demo: enterprise technology concepts | 2 | Show and name: REST, BPM workflow, async messaging, RAG, RBAC, audit, CI/CD, observability | Thanzeel (demo script) | Nov 25 |
| Demo: real-world use-case scenarios | 2 | 3 scripted personas (see section 6) | Thanzeel | Nov 25 |
| Demo: professionalism | 2 | Seeded demo data, scripted flow, backup video | Thanzeel | Nov 28 |
| **GitHub**: code quality and docs | 7 | Linting, typed code, docstrings, PR reviews, README with setup, architecture doc, API docs (OpenAPI) | Everyone, Thanzeel enforces | Nov 29 |
| GitHub: features and implementation | 5 | README "Features" section that separates core from extras, with screenshots | Thanzeel | Nov 29 |
| GitHub: tests and results | 3 | Backend unit and API tests, frontend tests, an end-to-end test; screenshots in `docs/test-results/` | Each owner for their module | Nov 29 |
| **Extra deliverables** | n/a | PPT file, demo video (URL or file), source code in team repo | Thanzeel submits | Dec 1 |

The demo (12) and the code (15) are 27 of the 33 points. The plan is built around a working, deployed, well-tested app first, with documents written in parallel from week 3.

---

## 2. Proposed tech stack

The goal is to keep every technology promised in the abstract while keeping it small enough for 4 people in 5 weeks. Everything runs locally with one `docker compose up`.

| Layer | Choice | Why |
|---|---|---|
| Frontend | **React + TypeScript + Vite**, Tailwind CSS, React Query | Fast to build, easy to test (Vitest) |
| Backend API | **Python FastAPI** + SQLAlchemy + Alembic | Python is the natural fit for the AI/RAG code, and it generates OpenAPI docs for free |
| Database | **PostgreSQL 16 + pgvector** | One database for tickets, users, audit log and the vector search, so there's no separate vector DB to run |
| Workflow engine | **Camunda 7 Run** (Docker) with BPMN models, driven over its REST API with external-task workers in Python | Matches the abstract. Fallback: a state machine in the backend, so the core lifecycle never depends on Camunda |
| Messaging | **Amazon SQS** (LocalStack locally, real SQS on AWS), with a dead-letter queue | Matches the abstract; the DLQ shows resilience |
| Workers | Python consumers: notification worker, SLA monitor, analytics worker | Shows independent services reacting to events |
| LLM | **Claude API** behind a small provider interface (Haiku for classification, Sonnet for RAG answers) | Cheap and fast for classification, stronger for grounded answers; the interface lets us swap providers if needed |
| Embeddings | `sentence-transformers` (`all-MiniLM-L6-v2`), run locally | Free, no extra API key |
| Auth | JWT login, roles: `employee`, `agent`, `admin` | Covers RBAC |
| CI/CD | **GitHub Actions**: lint, tests, Docker build on every PR; deploy on merge to `main` | Simpler than Jenkins (the abstract says "Jenkins/CI tooling", so this is in scope) |
| Cloud | **AWS**: one EC2 instance running Docker Compose, plus SQS. Optional: RDS | Cheapest and quickest path to a live URL |
| Observability | Structured JSON logs, `/health` and `/metrics` endpoints, **Prometheus + Grafana** dashboard | Visible in the demo |
| Testing | pytest + httpx (backend), Vitest + Testing Library (frontend), Playwright (one end-to-end flow) | Produces the "tests passing" screenshots |

**Decision needed this week:** confirm the stack at the kickoff meeting. The riskiest piece is Camunda; give it a timebox (working approval flow by Nov 15, or fall back to the in-app state machine and present Camunda as "designed, partially integrated").

### Architecture (one paragraph for the report)

The React web app talks to the FastAPI backend over REST. The backend stores tickets, users, SLA targets and audit records in PostgreSQL, and stores knowledge-base chunks with their embeddings in pgvector. When a ticket is created, the AI service classifies it (category, priority, support group) and runs a RAG query over the knowledge base to suggest a resolution with cited sources. Every state change publishes an event (TicketCreated, TicketAssigned, SLAWarning, TicketResolved, ...) to SQS, which independent workers consume to send notifications, watch SLAs and update analytics. Service requests that need approval go through a BPMN process in Camunda. Every AI action is written to the audit log so a human can review, accept or override it.

### Database design

**Engine:** PostgreSQL 16 with the **pgvector** extension. One database holds both the business data and the knowledge-base embeddings used for RAG. **Owner:** Navaneeth (schema, migrations, data access). Sukruti owns the knowledge-base tables, and Thanzeel owns hosting and backups.

**Where it runs**

| Environment | Setup |
|---|---|
| Local development | `pgvector/pgvector:pg16` container in Docker Compose, data in a named volume, port 5432 |
| CI (GitHub Actions) | Same image as a service container; tests run against a fresh database each run |
| AWS (demo) | Postgres container on the EC2 instance with an EBS volume and a nightly `pg_dump` to S3. Optional upgrade: Amazon RDS for PostgreSQL (pgvector is supported) if credits allow |
| Camunda | Uses its own separate schema/database so workflow tables don't mix with ours |

**Migrations and seed data:** SQLAlchemy models with **Alembic** migrations in `backend/migrations/`. Every schema change is a migration in a PR; nobody edits the database by hand. A `seed` command loads demo users, support groups, SLA policies, knowledge-base docs and sample tickets, so every environment (and the demo) starts the same.

**Main tables (first draft, refined in Week 1)**

| Table | Key columns | Purpose |
|---|---|---|
| `users` | id, name, email, password_hash, role (`employee`/`agent`/`admin`), group_id | Login and RBAC |
| `support_groups` | id, name (Network Ops, Service Desk, Cloud, Identity & Access, ...) | Where tickets get routed |
| `tickets` | id, number, type (`incident`/`request`), title, description, category, priority, status, requester_id, assignee_id, group_id, sla_due_at, created_at, resolved_at, closed_at | Core ticket record |
| `ticket_comments` | id, ticket_id, author_id, body, is_internal, created_at | Conversation on a ticket |
| `ticket_status_history` | id, ticket_id, from_status, to_status, changed_by, changed_at | Lifecycle history and SLA reporting |
| `sla_policies` | id, priority, response_minutes, resolution_minutes | SLA targets by priority |
| `ai_suggestions` | id, ticket_id, kind (`classification`/`resolution`), model, prompt_version, output (JSON), confidence, sources (JSON), accepted (bool), reviewed_by, created_at | Records every AI action for human review |
| `audit_log` | id, actor_id, action, entity_type, entity_id, details (JSON), created_at | Append-only audit trail |
| `kb_documents` | id, title, source_type (`guide`/`policy`/`resolved_ticket`), body, created_at | Knowledge-base articles |
| `kb_chunks` | id, document_id, chunk_index, content, embedding `vector(384)` | Embeddings for semantic search (HNSW index) |
| `notifications` | id, user_id, ticket_id, message, read, created_at | Written by the notification worker |
| `workflow_instances` | id, ticket_id, camunda_process_id, state | Links a ticket to its Camunda process |

**Report material:** an ER diagram (generated from the models or drawn in draw.io) goes in `docs/` and in the report's design section.

### Suggested repo layout

```
ticketsage/
├── backend/            FastAPI app (api/, models/, services/, ai/, workers/, tests/)
├── frontend/           React app (src/, tests/)
├── workflows/          Camunda BPMN files
├── kb/                 Knowledge-base source docs (markdown) + seed resolved tickets
├── infra/              docker-compose.yml, Prometheus/Grafana config, AWS deploy scripts
├── docs/               PLAN.md, architecture.md, API notes, test-results/ screenshots
├── .github/workflows/  CI and deploy pipelines
└── README.md
```

---

## 3. Features: core vs. extras

### Core (must work in the demo; worth 4 points)

1. **Login and RBAC**: employee, support agent, admin, each with its own view and permissions.
2. **Ticket management**: create incident or service request; fields for description, category, priority, status, requester, assigned group, SLA target; comments; full lifecycle (New → Assigned → In Progress → Resolved → Closed, plus Escalated).
3. **AI triage**: on create, the LLM suggests category, priority and support group, with a confidence score. The agent can accept or override.
4. **Knowledge base + RAG**: about 30 to 50 curated IT docs (VPN, password reset, laptop setup, SSO, printer, cloud access, ...) plus about 100 synthetic resolved tickets. Suggested resolution shows the cited source docs.
5. **Async events**: ticket events go to SQS; a notification worker consumes them (in-app notifications and/or email log).
6. **SLA tracking**: due time by priority; SLA monitor raises SLAWarning and SLABreached events; breaches are visible in the UI.
7. **Audit log**: every status change and every AI suggestion (with prompt version, sources, model, and whether a human accepted it).
8. **Agent queue and admin dashboard**: queue filtered by group; dashboard with counts by status, priority, SLA breaches, AI acceptance rate.
9. **Deployed on AWS** with CI/CD and `/health`.

### Extras (pick at least 3, call them out in the demo; worth 2 points)

| Extra | Owner | Effort |
|---|---|---|
| **Camunda approval workflow** for service requests (e.g. software access needs manager approval) | Navaneeth | M |
| **Self-service deflection**: before submitting, the employee sees AI answers from the KB; "this solved it" closes without a ticket (measure deflection rate) | Sukruti + Juilee | S |
| **Duplicate / related ticket detection** with vector similarity | Sukruti | S |
| **AI guardrails**: confidence threshold → human review; "I don't know" when retrieval is weak; prompt-injection filter on ticket text | Sukruti | S |
| **Feedback loop**: thumbs up/down on AI suggestions; resolved tickets get added to the KB | Sukruti + Navaneeth | S |
| **Grafana dashboard** with live metrics (tickets per minute, AI latency, SLA breaches, queue depth) | Thanzeel | S |
| **Resilience demo**: kill a worker, events wait in SQS, worker restarts and catches up; poison message goes to DLQ | Thanzeel | S |
| Slack / email notification integration | Thanzeel | S |
| AI-generated ticket summary for agents on long comment threads | Sukruti | S |

---

## 4. Team roles

Assignments are a starting point. Swap them at kickoff based on who is strongest at what.

### Thanzeel Hassan: Team lead, platform and DevOps, integration owner

Coordination:
- Run the kickoff (Oct 28) and two short syncs per week (suggested Sun and Wed, 20 to 30 min)
- Own the GitHub Project board: turn this plan into issues with owners and due dates; labels `core`, `extra`, `docs`, `test`, `bug`
- Set up branch protection on `main` (PR + 1 review + green CI)
- Integration owner: weekly merge-and-run check on Sundays, so problems surface early
- Own the demo script, the demo personas, the demo video recording and the final Canvas submission
- Final editor for the report and README

Build:
- Repo skeleton, Docker Compose (Postgres, LocalStack, Camunda, Prometheus, Grafana)
- GitHub Actions CI (lint + tests + build) and deploy to AWS EC2
- SQS setup, event publisher library, DLQ, notification worker
- Observability: structured logging, `/metrics`, Grafana dashboard
- Resilience demo and the end-to-end Playwright test

### Navaneeth Puklath: Backend core, database and workflow

- **Database owner:** schema design, Alembic migrations, seed data, ER diagram (see "Database design" in section 2)
- REST API: tickets CRUD, lifecycle transitions, comments, assignment, queues, OpenAPI docs
- JWT auth and RBAC
- SLA calculation and SLA monitor worker
- Audit log service
- Camunda BPMN model and external-task worker for the approval workflow
- Backend unit and API tests for these modules
- Report sections: database design, API design, workflow

### Sukruti Shah: AI, knowledge base and RAG

- Curate the knowledge base (`kb/`) and generate synthetic resolved tickets
- Ingestion pipeline: chunking, embeddings, pgvector storage, re-index command
- AI classification service (category, priority, group, confidence)
- RAG resolution suggestion with citations
- Guardrails, AI audit records, duplicate detection
- A small evaluation set (about 30 labeled tickets) to report classification accuracy and RAG quality in the report and slides
- AI tests (with the LLM mocked so CI does not need an API key)
- **Slides lead**
- Report sections: AI/RAG design, evaluation, risks and mitigations

### Juilee Giramkar: Frontend and UX

- React app: login, employee portal (submit, my tickets, self-service answers), agent workspace (queue, ticket detail with AI panel, accept/override), admin dashboard (charts, users, audit log viewer)
- Shared UI components, consistent styling, screenshots for README, report and slides
- Frontend tests (Vitest + Testing Library)
- **Report lead**: owns the Canvas template, structure, table of contents and references
- Report sections: introduction, UI, use cases

### Shared by everyone

- Write tests for your own module; take screenshots of your tests passing
- Every PR is reviewed by one other member
- Write your own report sections and make 2 to 3 slides for your area
- Present your part in the final presentation

---

## 5. Week-by-week timeline

### Week 1: Tue Oct 27 to Sun Nov 1: Foundations
| Who | Tasks |
|---|---|
| Thanzeel | Kickoff meeting (Wed Oct 28): confirm stack, roles, sync days. Create GitHub board and issues. Repo skeleton, Docker Compose, CI running lint + empty test suite. Branch protection. Request AWS account / credits and LLM API key. |
| Navaneeth | Finalize the table design in section 2 at kickoff, Postgres + pgvector in Compose with first Alembic migration and seed script, ticket CRUD endpoints, JWT auth with 3 seeded users per role |
| Sukruti | Choose KB topics and write/collect first 20 docs. Spike: embeddings into pgvector and a simple retrieval query |
| Juilee | Vite/React scaffold, routing, login page, layout, ticket submit form and "my tickets" list against mocked API |

**Milestone (Sun Nov 1):** `docker compose up` starts everything; you can log in and create a ticket through the API. CI is green.

### Week 2: Mon Nov 2 to Sun Nov 8: Ticket lifecycle and messaging
| Who | Tasks |
|---|---|
| Thanzeel | SQS (LocalStack) + event publisher, notification worker, DLQ. First AWS deploy (EC2) with a deploy workflow |
| Navaneeth | Lifecycle transitions with role checks, assignment, comments, groups/queues, audit log service, API tests |
| Sukruti | Full KB (30 to 50 docs + ~100 synthetic resolved tickets), ingestion pipeline, classification prompt v1 |
| Juilee | Agent queue, ticket detail page, status changes, comments, connect to real API |

**Milestone (Sun Nov 8):** Full ticket lifecycle works in the UI; events show up on SQS and the notification worker logs them; app is reachable on AWS.

### Week 3: Mon Nov 9 to Sun Nov 15: AI and workflow
| Who | Tasks |
|---|---|
| Thanzeel | `/health`, `/metrics`, structured logs, Prometheus + Grafana. Draft demo personas and script. Start README |
| Navaneeth | SLA targets + SLA monitor worker (SLAWarning/SLABreached events). Camunda approval BPMN + worker (**timebox: working by Nov 15 or fall back**) |
| Sukruti | AI triage endpoint and RAG suggestions with citations, AI audit records, mocked-LLM tests, evaluation set |
| Juilee | AI panel in ticket view (suggestions, sources, accept/override), self-service suggestions on the submit form, admin dashboard v1 |

**Milestone (Sun Nov 15):** Create a ticket → AI suggests category/priority/group and a cited fix → agent accepts → resolve → events + audit trail. All core features exist in rough form. Report outline agreed.

### Week 4: Mon Nov 16 to Sun Nov 22: Extras, hardening, tests
| Who | Tasks |
|---|---|
| Thanzeel | Resilience (retries, DLQ demo), Playwright end-to-end test, CI coverage report, deploy from `main` automatically. Weekly integration check |
| Navaneeth | RBAC hardening and security tests (wrong role → 403, input validation), Camunda polish, API tests to good coverage |
| Sukruti | Guardrails, duplicate detection, feedback loop, run evaluation and record numbers |
| Juilee | Dashboard charts, audit log viewer, UI polish, empty and error states, frontend tests |
| All | Start writing your report sections |

**Milestone: feature freeze Sun Nov 22.** After this only bug fixes, tests and docs. Seed the demo data on AWS.

### Week 5: Mon Nov 23 to Mon Nov 30: Polish, documents, demo (Thanksgiving Thu Nov 26)
| Date | Tasks |
|---|---|
| Mon Nov 23 to Tue Nov 24 | Bug bash together (everyone tests everyone else's features). Take all screenshots of passing tests into `docs/test-results/`. Report first draft complete (Juilee merges sections). |
| Wed Nov 25 | Slides first draft (Sukruti). Final demo script (Thanzeel). README complete with setup, features, screenshots, architecture diagram |
| Thu Nov 26 to Fri Nov 27 | Thanksgiving: light. Individual review of report and slides |
| Sat Nov 28 | Record the demo video (Thanzeel, with each member narrating their part). Slides final |
| Sun Nov 29 | Rehearsal 1 (timed). Report final draft with TOC and references. Code freeze, tag `v1.0` |
| Mon Nov 30 | Rehearsal 2. Final editor pass on the report. **Submit everything to Canvas today** as a dry run (resubmit if needed) |
| **Tue Dec 1** | Present. Make sure the AWS app is up an hour before. Have the video ready as a backup if the live demo fails |

---

## 6. Demo plan (12 points)

Three short real-world scenarios, about 8 to 10 minutes total:

1. **Employee, "VPN not connecting after password change"**: self-service suggests the KB article; employee still submits; AI classifies it as Network / High / Network Ops with sources. Show the event appear in the Grafana dashboard.
2. **Agent workflow**: agent sees it in the queue, reviews the AI suggestion, accepts the classification, applies the cited fix, resolves. Show the audit trail with the AI action and the human decision.
3. **Service request with approval**: "Need access to Salesforce" → Camunda approval process → manager approves → provisioning task → closed. Then show an SLA warning firing for an ignored ticket, and the resilience demo (stop the worker, create tickets, restart, it catches up).

While presenting, name the enterprise concepts as they appear: REST APIs, BPMN orchestration, async messaging, RAG, RBAC, auditability, CI/CD, observability, resilience.

---

## 7. Working agreements

- **Branches:** `feature/<short-name>` from `main`; PR into `main`; squash merge.
- **PRs:** 1 approving review + green CI; link the issue; include a screenshot for UI changes.
- **Commits:** small, descriptive messages.
- **Secrets:** never committed; use `.env` (with `.env.example` in repo) and GitHub Actions secrets.
- **Definition of done:** code merged, tests written and passing, documented in README or `docs/`, deployed.
- **Blocked for more than a day?** Post in the team chat and tag Thanzeel.
- **Academic integrity:** write our own code and text; cite any libraries, datasets, tutorials and AI tools used in the report's references.

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Camunda integration takes too long | Timebox to Nov 15; the core lifecycle runs on the in-app state machine regardless |
| LLM cost, latency or outage during demo | Use Haiku for classification, cache responses for demo tickets, mock LLM in tests, backup video |
| AI hallucinations | Answers only from retrieved sources, show citations, confidence threshold → human review |
| AWS issues on demo day | Deploy early (Week 2), keep a local Docker Compose setup ready on a laptop, backup video |
| Integration surprises late | Weekly Sunday integration check; feature freeze Nov 22 |
| Thanksgiving week availability | All features done by Nov 22; week 5 is docs and polish only |

## 9. Immediate next steps (this week)

1. Thanzeel: schedule the kickoff for Wed Oct 28 and share this plan.
2. Thanzeel: confirm AWS access (AWS Academy / credits) and get an LLM API key.
3. At kickoff: confirm stack and roles; each member picks up their Week 1 issues.
4. Thanzeel: create the repo skeleton and CI so everyone can start on Thursday.
