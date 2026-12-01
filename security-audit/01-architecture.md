# TicketSage security audit — Phase 1 architecture map

**Prepared by:** Navaneeth Puklath  
**Repository:** `cmpe272-git-happens/cmpe272-ticketsage`  
**Branch reviewed:** `testing`  
**Review date:** 2026-12-01  
**Method:** read-only source, configuration, documentation, and test inventory

## Scope and status

This is the architecture and attack-surface baseline requested by the audit prompt. No
scanner was installed, no active attack traffic was sent, no credentials were used, and
no application code was changed. The repository does not currently provide a populated
authorized external target or test account for dynamic testing, so Phase 2 is not started.

The map describes the code as checked out locally. Deployment settings, secrets, reverse
proxy configuration, cloud IAM, and database exposure must still be verified against the
actual environment before a risk can be called confirmed.

## Technology and deployment map

```text
Browser
  |
  | HTTPS / Caddy; SPA assets and /api/* reverse proxy
  v
React + Vite frontend (frontend/)
  |
  | JSON API, JWT bearer token, X-Request-ID
  v
FastAPI backend (backend/app/main.py)
  |-- auth, tickets, AI, KB, notifications, audit, health, metrics
  |-- JWT HS256 + scrypt password hashes + role checks
  |-- SQLAlchemy / psycopg
  v
PostgreSQL 16 + pgvector
  |-- users, tickets, comments, audit rows, AI suggestions, KB vectors,
  |   notifications, SLA/workflow state

Backend and workers
  |-- SNS/SQS event fan-out -> notification worker / AI worker
  |-- Operaton REST API <- Camunda workflow worker
  |-- OpenAI or Anthropic (optional, provider selected by configuration)
  |-- embedding model / vector search

Operations (optional profile)
  |-- Prometheus scrapes metrics
  |-- Grafana dashboards
  |-- LocalStack supplies local SNS/SQS
```

## Repository components

| Component | Location | Security-relevant responsibility |
|---|---|---|
| HTTP API | `backend/app/main.py`, `backend/app/api/` | Authentication, authorization, validation, ticket and audit operations |
| Security primitives | `backend/app/security.py`, `backend/app/config.py` | Password hashing, JWT creation/verification, role dependencies, secrets/configuration |
| Domain/data layer | `backend/app/models/`, `backend/app/db.py`, `backend/app/services/` | Persistence and ticket/SLA business rules |
| AI and retrieval | `backend/app/ai/`, `backend/app/kb/` | LLM calls, embeddings, prompt-injection checks, PII masking, source retrieval |
| Workers | `backend/app/workers/` | Asynchronous notification, AI, workflow, and SLA processing |
| Frontend | `frontend/src/` | Browser session, role-gated routes, ticket and queue UI |
| Edge proxy | `frontend/Caddyfile` | TLS/site address, static files, `/api/*` proxy, public metrics path block |
| Local/deployment infrastructure | `infra/` | PostgreSQL, LocalStack, Operaton, observability, AWS resources |
| Tests | `backend/tests/`, `frontend/src/**/*.test.*`, `frontend/e2e/` | Regression and authorization coverage |

## Trust boundaries and data flows

1. **Internet/browser to Caddy:** untrusted HTTP requests reach the public edge. Caddy
   serves the SPA and forwards `/api/*`. TLS behavior depends on `SITE_ADDRESS` and the
   deployed Caddy configuration.
2. **Caddy to FastAPI:** the API trusts its configured CORS origins and validates JWTs
   in application dependencies. Backend ports are also published by the development
   Compose file, so deployment-level network exposure matters.
3. **FastAPI to PostgreSQL:** ticket content, user records, comments, audit metadata,
   notifications, workflow state, and vector data are persisted through SQLAlchemy.
4. **FastAPI/workers to messaging:** ticket events can be sent through SNS/SQS. Queue
   permissions, redrive policies, and endpoint exposure are infrastructure controls.
5. **Application to AI providers:** optional provider calls can receive masked ticket or
   self-service text. Provider choice and API-key handling are configuration-dependent.
6. **Application to Operaton:** the workflow worker calls the internal Operaton REST API;
   workflow payloads and authorization between services require deployment verification.
7. **Operations to metrics:** `/metrics` is registered in FastAPI, while Caddy blocks the
   public `/api/metrics` path. Direct backend or Prometheus exposure is still a boundary.

## Authentication and authorization model

- `POST /auth/login` authenticates with an email/password and returns a JWT.
- `GET /auth/me` and all business endpoints use the current-user dependency unless
  explicitly listed as public in `endpoints.csv`.
- JWTs use HS256, an expiry setting, and the configured `JWT_SECRET`.
- `require_roles("agent", "admin")` and `require_roles("admin")` enforce route roles.
- Ticket-level visibility is additionally checked by `can_view`: employees can view their
  own tickets, while agents and admins have broader access.
- The frontend protects routes with `RequireAuth` and `RequireRole`; these are UI controls
  and do not replace backend authorization.

## Sensitive data inventory

Potentially sensitive data includes user names/emails and password hashes, ticket titles and
descriptions, comments, audit details, workflow decisions, AI prompts/responses, KB content,
notification text, vector embeddings, JWTs in the browser session, and provider credentials.
The code includes PII masking for self-service and similar-ticket text, but the deployed
logging, provider retention, database access, backups, and worker queues need environment-
specific verification.

## Static observations requiring validation

These are hypotheses for later validation, not confirmed exploitable findings:

- `.env.example` uses `JWT_SECRET=change-me` and development database credentials. A
  production deployment must prove that secrets are overridden and never committed.
- Compose publishes database, LocalStack, Operaton, backend, Prometheus, and Grafana ports
  for local use. Production network policy must prove these are not internet reachable.
- FastAPI enables credentials and wildcard methods/headers while origins come from config;
  the production origin allow-list should be checked against the real deployment.
- The visible Caddyfile does not set CSP, HSTS, frame-ancestors/X-Frame-Options, or a
  referrer policy. Confirm whether these headers are supplied elsewhere.
- Grafana's observability profile documents anonymous viewing and `admin/admin` for local
  development. This must not be carried into an exposed environment.
- `/health` and `/metrics` are registered without application authentication. Caddy blocks
  public metrics, but direct backend exposure and health response content require validation.

## Phase 1 exit criteria

- [x] Architecture and trust-boundary map created.
- [x] API endpoint inventory created in `endpoints.csv`.
- [x] STRIDE-oriented threat model created in `threat-model.md`.
- [ ] Authorized dynamic target, test accounts, and maintenance window supplied.
- [ ] User approval supplied before installing scanners or beginning Phase 2.
