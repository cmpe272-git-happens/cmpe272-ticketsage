# Thanzeel slides: platform, DevOps and observability

Slide-ready contents for the team deck (#93), in the same format as `docs/slides-navaneeth.md`. Each slide has a suggested visual, the bullets and a short speaker note. Screenshots referenced here are already in the repo.

## Slide 1 — One Compose stack, local and on AWS

**Visual:** the box diagram below, or the README architecture diagram.

```
Browser ─▶ Caddy (HTTPS) ─▶ React app
                     └─/api─▶ FastAPI ─▶ PostgreSQL 16 + pgvector
                                 │
                                 └─▶ SNS ticket-events ─┬─▶ SQS ticket-events ─▶ notification worker
                                                        └─▶ SQS ai-events     ─▶ AI triage worker
                     Operaton (BPMN engine) ◀─▶ workflow worker
```

- Every service runs in Docker Compose: Postgres, API, React, three workers and Operaton
- Same `infra/docker-compose.yml` locally and on AWS; a small override file switches to production
- Local: LocalStack stands in for SNS and SQS, so the stack runs on a laptop with no AWS account
- AWS (us-west-2): one EC2 instance, real SNS + SQS, Caddy with a Let's Encrypt certificate
- No AWS keys anywhere: the instance and the deploy pipeline use IAM roles
- Infrastructure is one CloudFormation template (`infra/aws/ticketsage.yaml`), plus a nightly database backup to S3
- Workflow engine: **Operaton**, the open-source continuation of Camunda 7 (same engine and REST API), because Camunda's images were removed from Docker Hub

**Speaker note:** "What runs in the demo is exactly what runs on a developer's laptop. The only differences are real SNS and SQS instead of LocalStack, HTTPS, and IAM roles instead of keys. We swapped Camunda for Operaton, its open-source continuation, when Camunda pulled its Docker images; the BPMN files and the REST API stayed the same."

## Slide 2 — CI/CD: every PR tested, every merge deployed

**Visual:** `docs/test-results/ci-run-main.png` (green CI run), plus the flow below.

```
PR ─▶ CI: ruff + pytest (Postgres+pgvector) · lint + typecheck + Vitest + build · Playwright E2E
merge to main ─▶ CI green ─▶ Deploy: GitHub OIDC ─▶ AWS role ─▶ Session Manager ─▶ deploy.sh on EC2 ─▶ health check
```

- GitHub Actions runs on every pull request and every push to `main`
- Backend: ruff lint and format check, pytest against a real Postgres 16 + pgvector, coverage report
- Frontend: oxlint, TypeScript check, Vitest component tests, production build
- End-to-end: Playwright drives a real browser through file ticket → AI triage → accept → resolve
- After CI passes on `main`, the Deploy workflow signs in to AWS with GitHub's OIDC token (no stored secrets) and runs `deploy.sh` on the instance through Session Manager
- `deploy.sh` fast-forwards, rebuilds only changed services, waits for the backend to be healthy, then the workflow checks `/api/health`
- `main` is never pushed to directly: one branch and one reviewed PR per issue

**Speaker note:** "Nobody deploys by hand. A merged PR that passes CI is live on AWS a few minutes later, and the pipeline holds no AWS keys: GitHub proves who it is with OIDC and AWS gives it a role that can only run the deploy on our one instance."

## Slide 3 — Observability and resilience

**Visual:** Grafana dashboard screenshot (`--profile observability`, see `infra/observability/`), or a `/metrics` excerpt and one JSON log line.

- `GET /metrics` in Prometheus format: requests by route and status, latency histograms, tickets created, events published, LLM calls, latency and tokens
- Each worker serves its own metrics (messages handled vs failed)
- Prometheus scrapes the API and workers; Grafana shows the "TicketSage overview" dashboard
- Structured JSON logs, one line per event, with an `X-Request-ID` that follows a request through the logs and is returned to the client
- Event publishing retries transient SNS/SQS errors with exponential backoff (3 attempts)
- Workers delete a message only after handling it; a failure leaves it on the queue, SQS retries it, and after 3 receives it moves to a dead-letter queue (`ticket-events-dlq`, `ai-events-dlq`)
- Workers are decoupled: if the AI worker is stopped, tickets are still created and its events wait in SQS until it restarts

**Example log line:**

```json
{"ts": "2026-11-27T18:04:12.345Z", "level": "INFO", "logger": "app.request", "message": "POST /tickets 201", "request_id": "3f2a9c...", "method": "POST", "route": "/tickets", "status": 201, "duration_ms": 41.7}
```

**Speaker note:** "Ticket creation never waits for the AI. The API writes the ticket, publishes one event and returns. If a worker is down, events wait in the queue; if a message keeps failing, it ends up in a dead-letter queue instead of blocking the others. Metrics and request ids let us see and trace all of this."
