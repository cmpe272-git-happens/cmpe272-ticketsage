# TicketSage full architecture guide

**Repository:** `cmpe272-git-happens/cmpe272-ticketsage`  
**Reviewed branch:** `testing`  
**Reviewed:** 2026-12-01  

This document explains where the system lives and how its parts work together. It is a
source-based architecture guide, not a deployment guarantee: production networking,
secrets, identity configuration, and cloud permissions must be checked separately.

## 1. System at a glance

TicketSage is a browser-based IT service-management application. A user signs in through
the React frontend, receives a JWT from the FastAPI backend, and uses that token for ticket,
queue, workflow, knowledge-base, notification, and audit operations. PostgreSQL stores the
system of record. Background workers consume events for AI triage, notifications, SLA work,
and workflow integration.

```text
                                      +----------------------+
                                      |  Optional external    |
                                      |  LLM / embeddings     |
                                      +----------^-----------+
                                                 |
+---------+       HTTPS        +-----------------+----------------+
| Browser | <----------------> | Caddy / frontend web container |
+----+----+                    | React/Vite SPA + API proxy      |
     |                         +-----------------+----------------+
     | JSON + Bearer JWT                         |
     +-------------------------------------------v
                               +--------------------------------+
                               | FastAPI backend                |
                               | auth, RBAC, tickets, AI, KB,    |
                               | notifications, audit, metrics  |
                               +---+-----------+----------+-----+
                                   |           |          |
                                   |           |          +----------------+
                                   |           |                           |
                                   v           v                           v
                         +---------+--+  +-----+-----------+      +--------+---------+
                         | PostgreSQL |  | SNS/SQS         |      | Operaton         |
                         | + pgvector |  | ticket events   |      | workflow engine  |
                         +------+-----+  +--+------------+-+      +--------^---------+
                                ^           |            |                  |
                                |           v            v                  |
                         +------+-----+ +--+---------+ +-+----------------+ |
                         | AI worker | | Notification| | Camunda worker  |-+
                         | + SLA     | | worker      | |                 |
                         +----------+ +------------+ +-----------------+
```

## 2. Repository layout

| Path | Purpose |
|---|---|
| `backend/app/main.py` | Creates the FastAPI application, middleware, CORS, and router registration |
| `backend/app/api/` | HTTP route modules for authentication, tickets, AI, KB, notifications, audit, health, and metrics |
| `backend/app/security.py` | Password hashing, JWT issuance/verification, current-user lookup, and role dependencies |
| `backend/app/config.py` | Environment-backed settings such as database URL, JWT settings, CORS, AI provider, and queue configuration |
| `backend/app/db.py` | SQLAlchemy engine/session setup and database dependency |
| `backend/app/models/` | SQLAlchemy persistence models for core, AI, KB, notification, and related records |
| `backend/app/services/` | Domain services, including ticket and SLA behavior |
| `backend/app/ai/` | Classification, suggestions, feedback, duplicate detection, prompt-injection checks, and AI schemas |
| `backend/app/kb/` | Embeddings, ingestion, chunking, search, and resolved-ticket knowledge-base support |
| `backend/app/events/` | Event schemas and message publishing |
| `backend/app/workers/` | Long-running consumers for AI, notifications, SLA, and workflow processing |
| `backend/app/workflows/` | Operaton/Camunda client and workflow integration logic |
| `backend/tests/` | Backend unit and integration tests |
| `frontend/src/AppRoutes.tsx` | Browser route tree and role-gated pages |
| `frontend/src/api/` | Browser API clients and request/query helpers |
| `frontend/src/auth/` | Frontend authentication state and route guards |
| `frontend/src/pages/` | Login, tickets, queue, dashboard, approvals, audit, and error pages |
| `frontend/src/components/` | Shared layout, badges, fields, alerts, and reusable UI |
| `frontend/e2e/` | Playwright browser journeys |
| `frontend/Caddyfile` | Production static-file serving and `/api` reverse proxy |
| `infra/docker-compose.yml` | Local multi-container runtime |
| `infra/aws/` | AWS infrastructure templates and deployment-related resources |
| `infra/observability/` | Prometheus configuration and Grafana dashboards |
| `workflows/` | BPMN definitions mounted into the workflow engine |
| `docs/` | Product contracts, setup instructions, events, testing, and operational notes |

## 3. Frontend architecture

### Entry and routing

The frontend is a React/Vite single-page application. `frontend/src/AppRoutes.tsx` defines
the browser routes:

```text
/login                 public login page
/tickets               authenticated user's tickets
/tickets/new           authenticated ticket creation
/tickets/:id           authenticated ticket details
/queue                 agent/admin queue
/dashboard             admin dashboard
/approvals             admin workflow approvals
/audit                 admin audit log
/*                     not-found page
```

`RequireAuth` protects the authenticated layout. `RequireRole` hides or redirects pages
that are not appropriate for the current role. These controls improve the user experience;
the backend repeats authorization checks and remains the security boundary.

### Browser request lifecycle

```text
1. User opens the SPA.
2. React loads the route and auth state.
3. Login page sends credentials to POST /auth/login.
4. Backend validates the account and returns a JWT.
5. Frontend stores its session state and sends Authorization: Bearer <token>.
6. API client receives JSON, handles errors, and invalidates/refetches queries as needed.
7. React renders the page from the response and local query state.
```

Queue filtering and sorting are client-side behavior. The queue first obtains the permitted
ticket data and triage hints, then applies the selected view and filters before sorting and
rendering rows. This does not expand the records the backend returns.

## 4. Backend architecture

### Application startup

`backend/app/main.py` performs the following startup work:

1. Loads settings from environment variables.
2. Configures structured or text logging.
3. Creates the FastAPI application.
4. Adds CORS middleware using configured origins.
5. Adds request observation middleware, request IDs, latency metrics, and route logging.
6. Registers the health, metrics, auth, similar-ticket, ticket, AI, KB, notification, and
   audit routers.

### Request processing

```text
HTTP request
   |
   v
Request-ID middleware -> route metrics and structured request log
   |
   v
CORS middleware
   |
   v
FastAPI route + Pydantic request validation
   |
   +--> current_user / require_roles dependency when protected
   |
   +--> SQLAlchemy session from get_db
   |
   +--> service, AI, event, or workflow operation
   |
   v
Pydantic response model -> JSON response + X-Request-ID
```

### API areas

| API area | Main responsibility | Typical roles |
|---|---|---|
| `/auth` | Login and current-user profile | Login is public; profile requires JWT |
| `/tickets` | Create, list, view, edit, comment, queue, stats, and workflow | Employees, agents, and admins according to operation |
| `/tickets/{id}/ai-suggestion` | Read, rate, accept, or override AI suggestions | Agents and admins |
| `/tickets/similar` | Detect possible duplicate tickets | Signed-in users, visibility-scoped |
| `/kb` | Self-service answers and solved events | Signed-in users |
| `/notifications` | Read own notifications and mark them read | Signed-in users, own records |
| `/audit` | Query audit history and actor filters | Admins |
| `/health` | Liveness/readiness-style database check | Public in the current API |
| `/metrics` | Prometheus metrics | Public in FastAPI; blocked by the shown Caddy path |

## 5. Authentication and authorization

### Authentication

```text
credentials
   -> POST /auth/login
   -> password verification using scrypt hash
   -> JWT signed with configured JWT_SECRET
   -> expiry set by JWT_EXPIRES_MINUTES
   -> browser sends Bearer token on protected calls
   -> backend decodes token and loads the user
```

The token identifies the user and expiration. The backend does not rely only on frontend
route visibility. Each protected route obtains a backend user through `current_user` or
uses a role dependency.

### Roles

The application uses employee, agent, and admin roles. The effective access pattern is:

| Role | Typical capabilities |
|---|---|
| Employee | Create tickets, view own tickets, comment on own visible tickets, use self-service |
| Agent | Work queues, view and update permitted tickets, use AI suggestions, triage |
| Admin | Agent capabilities plus administration, approval, statistics, and audit access |

Ticket-level access is separate from route-level role access. `can_view` allows agents and
admins broader access while limiting employees to tickets they requested. Notifications are
checked against the notification owner, and audit endpoints require admin access.

## 6. Ticket lifecycle

```text
Employee submits ticket
        |
        v
POST /tickets validates and persists ticket
        |
        +--> audit event / ticket event
        |
        +--> SNS/SQS fan-out when configured
                    |
                    +--> AI worker creates classification/suggestion
                    +--> notification worker creates user notification
                    +--> SLA/workflow processing observes state
        |
        v
Agent queue loads visible tickets and triage hints
        |
        +--> agent updates assignment, status, priority, group, or comments
        +--> agent accepts/overrides AI suggestion
        +--> approval/workflow route may involve admin
        |
        v
Resolved/closed ticket can contribute to KB workflows and audit history
```

Ticket writes are performed through API validation and domain logic. Events are asynchronous,
so the ticket response and worker-derived notification/AI state may not become visible at
the exact same instant.

## 7. AI and knowledge-base architecture

### Self-service path

```text
New-ticket form text
   -> POST /kb/suggest
   -> per-user rate limiter
   -> prompt-injection detector
   -> PII masking and ticket-text construction
   -> employee-scoped KB retrieval
   -> embedding model / vector search
   -> configured LLM with timeout
   -> answer and cited source identifiers
   -> self-service event records user/document IDs, not raw text
```

The code documents a fake provider for local/CI use. Real providers are selected by
configuration and may be OpenAI or Anthropic. Provider keys should remain in runtime secret
storage and provider retention settings must be reviewed separately.

### Agent triage path

```text
Ticket-created event
   -> AI worker
   -> classification and KB retrieval
   -> suggestion persisted with ticket relationship
   -> agent/admin reads suggestion
   -> accept, override, or feedback endpoint
   -> ticket/audit/event state updated
```

Prompt-injection detection and PII masking reduce risk but do not make arbitrary model
output trusted. AI output is a suggestion and should be treated as untrusted input to domain
decisions and workflow actions.

## 8. Event and worker architecture

The local Compose stack uses LocalStack for SNS/SQS. In a cloud deployment, the same logical
flow can use AWS SNS/SQS resources.

```text
FastAPI transaction/event publisher
          |
          v
       SNS topic
       /       \
      v         v
ticket-events  ai-events
      |         |
      v         v
notification   AI worker
worker
```

Workers are separate processes and communicate through the database and queues rather than
through browser requests. Dead-letter queues are configured for failed event handling in the
local setup. The worker code and cloud IAM policies should be checked for least privilege,
idempotency, replay handling, and safe message parsing.

The workflow worker communicates with the Operaton container over the Docker network. BPMN
files are mounted from `workflows/`. The workflow engine is not a browser-facing component
and should remain private in production.

## 9. Data architecture

PostgreSQL with pgvector is the primary persistence layer. Conceptually, its data groups are:

```text
Identity:       users and role data
ITSM:           tickets, comments, groups, assignment, status, SLA state
AI:             suggestions, feedback, self-service events, embeddings
Knowledge:      documents and searchable chunks/vectors
Operations:     notifications, audit entries, workflow-related state
```

The database is reached by the backend and workers. The local Compose file publishes a host
database port for development; production should restrict database access to the application
network and use managed secret rotation, encrypted storage, backups, and audited access.

## 10. Deployment architecture

### Local Compose

`infra/docker-compose.yml` defines:

```text
db                    PostgreSQL + pgvector
localstack             local SNS/SQS
camunda                Operaton workflow engine
backend                FastAPI/uvicorn application
notification-worker    ticket-event consumer
ai-worker              AI triage consumer
camunda-worker         workflow integration consumer
frontend               Vite development server
prometheus             optional observability profile
grafana                optional observability profile
```

The development stack intentionally exposes several host ports for local use. This is
convenient for development but is not a safe default for an internet-facing deployment.

### Production edge

The production frontend image uses Caddy to:

1. Obtain/serve TLS when `SITE_ADDRESS` is a real hostname.
2. Serve compiled SPA assets.
3. Forward `/api/*` to the backend.
4. Return 404 for the public metrics path.
5. Fall back unknown frontend routes to `index.html`.

The backend, database, queue services, workflow engine, and workers should be placed on
private networks. Public ingress should terminate at the edge proxy or a controlled cloud
load balancer.

## 11. Observability and auditability

The backend emits request IDs, route-level request counts, latency metrics, and structured
request logs. Prometheus can scrape metrics and Grafana can display the supplied dashboard.
Application audit records capture human and system actions for admin review.

Operational controls to verify in a real deployment:

- logs do not contain JWTs, passwords, API keys, raw ticket secrets, or unmasked prompts;
- metrics labels do not contain user-controlled high-cardinality or sensitive values;
- audit records cannot be edited by ordinary users;
- Grafana is authenticated and not using local development anonymous/admin defaults;
- retention and access policies exist for logs, audits, database backups, and queues.

## 12. End-to-end example: creating and processing a ticket

```text
1. Employee signs in at /login.
2. Frontend calls POST /auth/login and receives a JWT.
3. Employee completes the new-ticket form.
4. Frontend may call /kb/suggest and /tickets/similar while typing.
5. Frontend calls POST /tickets.
6. Backend authenticates the JWT, validates input, stores the ticket, and publishes an event.
7. Notification worker consumes the event and stores a notification.
8. AI worker consumes the event, retrieves permitted KB context, and stores a suggestion.
9. Agent opens /queue; backend returns only records permitted for that agent.
10. Agent filters/sorts the already-authorized queue in the browser.
11. Agent updates the ticket or accepts/overrides the AI suggestion.
12. Backend applies role and visibility rules, records audit/event information, and workers
    continue downstream processing.
```

## 13. Key design assumptions to verify

- Every production environment overrides development credentials and `JWT_SECRET`.
- The backend is not directly reachable from the public internet.
- Database, queue, workflow, Prometheus, and Grafana ports are private.
- CORS allows only the intended frontend origins.
- Edge headers provide CSP, HSTS, clickjacking, referrer, and MIME-sniffing protections.
- AI providers receive only the minimum masked data and have approved retention settings.
- Worker IAM permissions are separate and least-privileged.
- Audit logs, backups, and secrets have access controls and retention policies.
- Dynamic authorization tests are run with approved employee, agent, and admin accounts.

## Related Phase 1 documents

- [Architecture and trust-boundary baseline](01-architecture.md)
- [Endpoint inventory](endpoints.csv)
- [Threat model](threat-model.md)
