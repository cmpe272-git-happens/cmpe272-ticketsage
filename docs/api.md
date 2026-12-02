# TicketSage REST API

The API is served by FastAPI at `http://localhost:8000`; interactive OpenAPI docs are at `/docs` (on AWS: https://ticketsage.duckdns.org/api/docs, with every path under `/api`). JSON fields use `snake_case`. Protected endpoints require `Authorization: Bearer <access_token>`.

## Authentication

`POST /auth/login`

```json
{"email":"employee1@ticketsage.local","password":"ticketsage"}
```

Returns `200` with `{ "access_token": "...", "token_type": "bearer", "user": User }`. Invalid credentials return `401`. `GET /auth/me` returns the signed-in `User`.

## Ticket model

```json
{
  "id": 1, "number": "INC-1001", "type": "incident",
  "title": "VPN is unavailable", "description": "VPN fails after login",
  "category": "network", "priority": "high", "status": "new",
  "requester_id": 1, "assignee_id": null, "group_id": null,
  "requester_name": "Elena Rossi", "assignee_name": null,
  "sla_due_at": "2026-11-19T20:00:00Z", "created_at": "2026-11-19T18:00:00Z",
  "resolved_at": null, "closed_at": null
}
```

`requester_name` and `assignee_name` are the people's names (`assignee_name` is `null` when unassigned), so the UI can show "Elena Rossi" instead of "#12"; the id fields stay. Comments likewise have `author_id` and `author_name`. Names are never sent to the LLM (the AI masks the requester's name first).

`type` is `incident` or `request`; category is `access`, `software`, `hardware`, `network`, `email`, `cloud`, `security` or `other`; priority is `low`, `medium`, `high` or `critical`; status is `new`, `assigned`, `in_progress`, `resolved`, `closed` or `escalated`.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/tickets` | Employee creates a ticket. Returns `201 Ticket`. |
| `GET` | `/tickets?mine=true` | List the current user's tickets, newest first. Agents/admins may omit `mine` for all tickets. Search, sorting and filters on the Queue and My tickets pages run in the browser on this list. |
| `GET` | `/tickets/{id}` | Read a ticket the user owns or an agent/admin can access. |
| `PATCH` | `/tickets/{id}` | Update fields. Agents/admins may assign tickets; the assignee must be an agent or admin and the group must exist (`422` otherwise; `null` unassigns). Status changes follow the lifecycle state machine. |
| `POST` | `/tickets/{id}/comments` | Add `{ "body": "...", "is_internal": false }`. Only agents and admins can post internal notes; an employee's comment is always public. |
| `GET` | `/tickets/{id}/comments` | List comments oldest first. Employees never get internal notes. |
| `GET` | `/tickets/groups` | List support groups. |
| `GET` | `/tickets/queues/{group_id}` | Agent/admin queue for a support group: open tickets (not resolved or closed), oldest first. |
| `POST` | `/tickets/{id}/approval` | Admin manager approves or rejects a service request with `{ "decision": "approve", "note": "..." }`; records workflow status and audit history. |
| `GET` | `/tickets/{id}/workflow` | Read the service-request workflow status and Operaton (Camunda 7 API) process instance id. |
| `GET` | `/tickets/triage-hints` | Agents/admins. Open tickets nobody has triaged yet, most urgent first: `[{ "ticket_id", "triage_due_at", "triage_breached", "ai_category", "ai_priority", "ai_support_group_id" }]` (AI values `null` while it is pending or if it failed). See "SLA" below. |
| `GET` | `/tickets/stats` | Admin only. Dashboard numbers: see "Dashboard stats" below. |
| `GET` | `/audit` | Admin only. Audit log, newest first: `{ "items": [AuditEntry], "total": 132 }`. Filters: `ticket_number` (any case), `actor_id`, `actor_type` (`human`, or `system` for entries with no person: AI suggestions and SLA breaches), `limit` (1 to 200, default 50) and `offset`. |
| `GET` | `/audit/actors` | Admin only. The people who appear in the audit log, by name, for the viewer's filter. |
| `GET` | `/notifications` | The signed-in user's notifications, newest first. |
| `PATCH` | `/notifications/{id}/read` | Mark one of your notifications read. |
| `GET` | `/health` | No auth. `{"status": "ok", "database": "ok"}`, or `503` when the database is unreachable. |
| `GET` | `/metrics` | No auth; Prometheus format. Blocked by Caddy on AWS. |

The AI endpoints (`/tickets/{id}/ai-suggestion` and its `accept`, `override` and `feedback`, `/tickets/similar`, `/tickets/{id}/similar`, `/kb/suggest` and `/kb/suggest/solved`) are documented in [ai-api.md](ai-api.md).

An `AuditEntry` has `id`, `created_at`, `action` (such as `ticket.status_changed` or `ai_suggestion.accepted`), `actor_id`, `actor_name` and `actor_role` (all `null` for the system), `entity_type`, `entity_id`, `ticket_number` and `details` (the JSON the action recorded, such as `{"from": "new", "to": "assigned"}`).

### SLA

Both targets count from `created_at`, so time waiting in the queue counts (#188):

- **Triage (response):** set at creation to created + `response_minutes` of the default priority (medium), then of the AI's suggested priority once the AI has run. It stops once the ticket is triaged: assigned, moved out of `new`, or given a category, priority and group. The SLA monitor warns at 80% and breaches at the due time. Not part of the `Ticket` response, so employees never see what the AI suggested.
- **Resolution:** `sla_due_at` = created + `resolution_minutes` of the ticket's priority, whenever the priority is set: at creation, Accept, Override, or `PATCH` ("Save triage").

### Dashboard stats

`GET /tickets/stats` returns `by_status` and `by_priority` (ticket counts), `sla_breaches`, and:

- `ai_acceptance_rate`: accepted ÷ (accepted + overridden), from the agents' decisions on AI suggestions (0 to 1). Only decided suggestions count: pending, failed and not yet decided ones are left out. `0.0` when nothing has been decided yet.
- `ai_decisions`: how many AI suggestions were accepted or overridden, so the dashboard can tell "0% of 0" from "0% of 12".
- `self_service_shown`, `self_service_solved` and `deflection_rate`: self-service answers shown on the New ticket form, "That fixed it" clicks (`POST /kb/suggest/solved`, see `docs/ai-api.md`), and solved ÷ shown (`0.0` when nothing was shown).

Validation errors use FastAPI's `422` response. Missing or inaccessible tickets return `404`; invalid lifecycle transitions return `409`; insufficient role returns `403`. A requester can `PATCH` only the `title` and `description` of their own ticket; `category` and `priority` are set by agents and admins (`403` "Only agents can triage tickets"). Service requests start the BPMN approval process in Operaton (the Camunda 7 fork) when it is available, and fall back to the tracked in-app workflow status when it is not. An approval still waiting after 24 hours is flagged by the workflow worker: the ticket's status and `workflow_status` become `escalated` and a `workflow.escalated` audit row is written; nobody is reassigned.

## Seed accounts

The seed command creates `employee1..3`, `agent1..3`, and `admin1..3` at `@ticketsage.local`, all with password `ticketsage`, plus four support groups and four SLA policies. Run `python seed.py` from `backend/` (it also creates any missing tables; this is how the Compose and AWS databases are built). For an empty database outside Compose you can run `alembic upgrade head` first instead. `python seed.py --demo` also loads the demo personas and tickets (see the README, "Load demo data").
