# Ticket events

Every change to a ticket publishes one event to the **`ticket-events`** SNS topic. SNS copies it to each worker's own SQS queue, so workers (notifications and AI today) consume events on their own and never take each other's messages. The API never waits for them.

```
API ──publish once──▶ SNS ticket-events ──┬──▶ SQS ticket-events (all events)          ──▶ notification worker
                                          └──▶ SQS ai-events (TicketCreated, TicketResolved) ──▶ AI worker
```

| | Local (Docker Compose) | AWS |
|---|---|---|
| Topic | `ticket-events` in LocalStack | `ticket-events` in real SNS (`SNS_TOPIC_ARN` = the stack's `TopicArn` output) |
| Queues | `ticket-events`, `ai-events` in LocalStack | the same, in real SQS |
| Dead-letter queues | `ticket-events-dlq`, `ai-events-dlq` | the same |
| Endpoint | `SQS_ENDPOINT_URL=http://localstack:4566` for SNS and SQS (`http://localhost:4566` from your machine) | `SQS_ENDPOINT_URL` empty, credentials from the EC2 IAM role |

The topic, queues and subscriptions are created by [`infra/localstack/init-sqs.sh`](../infra/localstack/init-sqs.sh) when LocalStack starts, and by [`infra/aws/ticketsage.yaml`](../infra/aws/ticketsage.yaml) on AWS. A message that is received **3 times** without being deleted moves to its queue's dead-letter queue, where it stays for 14 days.

**Fan-out details**
- **Raw message delivery** is on for both subscriptions: a queue receives the event JSON and its `event_type` / `schema_version` message attributes exactly as published, the same as a message sent straight to SQS. Consumers don't change.
- The **`ai-events`** subscription has a filter policy on the `event_type` attribute, so it only receives `TicketCreated` (AI triage, #41) and `TicketResolved` (feedback loop, #73).
- **Adding a worker** means a new queue, its DLQ and a subscription (with a filter if it needs only some events). The publisher and the other workers don't change.
- If `SNS_TOPIC_ARN` is empty, the publisher sends straight to the `ticket-events` queue as before SNS (no fan-out). This keeps old `.env` files working until the topic exists.

## Publishing an event

```python
from app.events import EventType, publish

publish(
    EventType.TICKET_ASSIGNED,
    {
        "ticket_id": ticket.id,
        "actor_id": current_user.id,
        "data": {"assignee_id": 12, "support_group": "Network Ops", "previous_assignee_id": None},
    },
)
```

- Call `publish` **after** the database commit, so a consumer never sees an event for a change that was rolled back.
- `publish` retries transient SNS/SQS errors (throttling, connection errors) up to 3 attempts with exponential backoff (0.2s, 0.4s). Permanent errors (missing topic or queue, access denied) fail at once.
- If every attempt fails it raises `app.events.PublishError`. The caller decides what to do; for ticket endpoints, log it and still return success, because the ticket change is already saved.
- Unknown event types and unknown top-level fields are rejected before anything is sent.

## The envelope (shared by every event)

The message body (on the topic and in every queue) is this JSON object:

```json
{
  "event_id": "3ab8aac2-3f2f-4062-bbd6-c261fef1e31b",
  "event_type": "TicketStatusChanged",
  "schema_version": 1,
  "occurred_at": "2026-11-07T23:31:45.674135Z",
  "ticket_id": 5,
  "actor_id": 2,
  "data": { "from_status": "assigned", "to_status": "in_progress" }
}
```

| Field | Type | Set by | Meaning |
|---|---|---|---|
| `event_id` | UUID string | publisher | Unique per event. Consumers use it to ignore duplicates |
| `event_type` | string | caller | One of the names below |
| `schema_version` | integer | publisher | Currently `1`. Bumped only when a field is removed or changes meaning |
| `occurred_at` | ISO 8601 UTC | publisher | When the event was created |
| `ticket_id` | integer | caller | The ticket the event is about |
| `actor_id` | integer or `null` | caller | User who caused it; `null` for system events (SLA monitor, AI) |
| `data` | object | caller | Event-specific fields, listed below |

Each message also carries two **message attributes**, `event_type` (String) and `schema_version` (Number), so a consumer or a subscription filter can route without parsing the body.

The envelope is defined in code as `app.events.TicketEvent`; a consumer reads a message with `TicketEvent.from_message_body(message["Body"])`.

## Event types

Statuses are lowercase: `new`, `assigned`, `in_progress`, `escalated`, `resolved`, `closed`. Priorities: `low`, `medium`, `high`, `critical`.

| Event | When | `actor_id` | `data` fields |
|---|---|---|---|
| `TicketCreated` | A ticket is submitted | requester | `title`, `type` (`incident` or `request`, from `TicketType` in `backend/app/taxonomy.py`), `number` (e.g. `INC-1005`) |
| `TicketAssigned` | Assignee or support group changes (not on other updates, #199) | agent or admin | `assignee_id`, `group_id`, `support_group` (name), `previous_assignee_id` |
| `TicketStatusChanged` | Any status change | user who changed it | `from_status`, `to_status` |
| `CommentAdded` | A comment is posted | comment author | `comment_id`, `author_id`, `internal` (bool, agent-only note) |
| `SLAWarning` | SLA due time is close (sent once per ticket) | `null` | `sla_due_at`, `minutes_remaining`, `priority` |
| `SLABreached` | SLA due time has passed and the ticket is still open | `null` | `sla_due_at`, `minutes_overdue`, `priority` |
| `TicketResolved` | Status becomes `resolved` | agent or admin | `from_status`, `to_status` |
| `TicketClosed` | Status becomes `closed` | agent or admin | `from_status`, `to_status` |

A status change to `resolved` or `closed` publishes **only** the specific `TicketResolved` / `TicketClosed` event (with the same `data` as `TicketStatusChanged`), not `TicketStatusChanged` as well. The notification worker would print a `data.resolution` text if one were present, but the API does not send one today.

**Triage SLA (#188).** `monitor_triage()` sends the same two SLA events for a ticket nobody has triaged (no assignee, not started, and not all of category, priority and group set) by its `triage_due_at`. Their `data` has `"kind": "triage"`, `due_at`, `minutes_remaining` or `minutes_overdue`, and `notify_user_ids`: the agents of the group the AI suggested, or every agent if it suggested none. A breach also writes the audit entry `ticket.triage_breached`.

**SLA monitor runner.** `monitor_slas()` and `monitor_triage()` (`backend/app/workers/sla_monitor.py`) are not run on a schedule in Compose or on AWS; they publish these events only when called (for example from a Python shell in the backend container). The demo seed sets the SLA flags on its breached tickets directly.

Fields inside `data` may be added without bumping `schema_version`, so consumers should ignore fields they don't know.

## Rules for consumers

1. **Delivery is at least once.** SQS (and publisher retries) can deliver the same event twice; skip any `event_id` already handled.
2. **Order is not guaranteed** on a standard queue. Use `occurred_at` when order matters, and re-read the ticket from the database when you need its current state.
3. **Delete the message only after it is handled.** If the handler fails, leave it; it becomes visible again after 30 seconds and moves to `ticket-events-dlq` after 3 failed receives.
4. Check `schema_version` and send messages with an unknown version to the DLQ instead of guessing.

## Notification worker

`app.workers.notifications` is the first consumer. It long-polls `ticket-events`, writes one row per person to the `notifications` table, logs every event, and deletes the message only after the rows are committed. Docker Compose runs it as the `notification-worker` service.

| Event | Who is notified | Message |
|---|---|---|
| `TicketCreated` | requester (`data.requester_id`, else `actor_id`) | We received your ticket INC-1005 "VPN down". |
| `TicketAssigned` with a new assignee | new assignee; requester | Ticket INC-1005 was assigned to you. / Your ticket INC-1005 was assigned to Network Ops. |
| `TicketAssigned`, same assignee (only the group changed) | requester | Your ticket INC-1005 was routed to Network Ops. |
| `TicketStatusChanged` | requester (skipped for `assigned`, which `TicketAssigned` covers) | Your ticket INC-1005 is now in progress. |
| `CommentAdded` | assignee; requester too unless `internal` is true; never the author | New comment on (your) ticket INC-1005. |
| `SLAWarning` / `SLABreached` | assignee | SLA warning: ticket INC-1005 is due in 15 minutes. |
| `SLAWarning` / `SLABreached` with `kind: "triage"` | `notify_user_ids` | Triage due: ticket INC-1005 needs triage within 3 minutes. / Triage overdue: ticket INC-1005 is waiting for triage by 5 minutes. |
| `TicketResolved` | requester | Your ticket INC-1005 was resolved. |
| `TicketClosed` | requester | Your ticket INC-1005 was closed. |

- Messages name the ticket by the number people see in the app, read from the `tickets` table (`TicketCreated` carries it as `data.number`). They fall back to `#5`, the database id, only if the number is unknown.
- The person who caused an event is not notified about it, except for the `TicketCreated` confirmation.
- Except for `TicketCreated`, the requester and assignee are read from the `tickets` table.
- `notifications` has a unique `(event_id, user_id)`, so a redelivered event never notifies anyone twice (rule 1 above).
- Unreadable messages, unknown event types and unknown `schema_version`s are logged and left on the queue, so they reach `ticket-events-dlq` after 3 receives. Database errors are left too, so SQS retries them after the 30 second visibility timeout.
- `user_id` and `ticket_id` in `notifications` have no foreign keys, so the worker can run before the ticket tables exist.

```bash
# Follow the worker in Docker Compose
docker compose -f infra/docker-compose.yml logs -f notification-worker

# Or run it on your machine (from backend/, with db and localstack up)
SQS_ENDPOINT_URL=http://localhost:4566 \
DATABASE_URL=postgresql+psycopg://ticketsage:ticketsage@localhost:5432/ticketsage \
python -m app.workers.notifications --create-tables
```

## AI worker

`app.workers.ai` runs AI triage (#41). It long-polls the **`ai-events`** queue, which the `ticket-events` SNS topic fills with `TicketCreated` and `TicketResolved` only (the SNS fan-out). Docker Compose runs it as the `ai-worker` service.

| Event | What the worker does |
|---|---|
| `TicketCreated` | Uses the `pending` suggestion the API saved with the ticket (the AI panel shows "AI is analysing" from the start and polls), masks the ticket (including the requester's name and username), classifies it, suggests a fix from the KB with cited sources, fills in the suggestion and writes an `ai_suggestion.created` audit entry (labels and ids only, no ticket text) |
| `TicketResolved` | Acknowledged and deleted; nothing else yet. Adding resolved tickets to the KB automatically is not built (the KB's past tickets come from `kb/resolved_tickets.json`) |

- **At least once:** a ticket that already has a finished suggestion is skipped, and a `pending` row left by a crash is reused, so a redelivered event never creates a second suggestion or extra LLM calls.
- **LLM errors are not retried here:** they are saved as a `failed` suggestion (the agent handles the ticket manually) and the message is deleted. Unreadable messages, unknown schema versions and database errors are left on the queue for a retry and then `ai-events-dlq`.
- **Safety net:** every `AI_WORKER_SWEEP_SECONDS` (60) the worker triages open tickets from the last hour with no finished suggestion (none, or only the `pending` row), for example when publishing the event failed. It waits 30 s first, so the event normally wins. If the worker is down, the panel shows "timed out" after 120 s and the agent triages by hand; the worker still fills the suggestion in when it is back.
- **Existing tickets** (e.g. demo seed data) are never triaged by surprise. To do it on purpose: `python -m app.workers.ai --backfill` (with a real LLM add `--confirm`; about 2 calls per open ticket).
- Messages are received one at a time: a triage takes a few seconds and a batch could outlast the 30 s visibility timeout.

```bash
docker compose -f infra/docker-compose.yml logs -f ai-worker   # "Handled TicketCreated ... for ticket 5: ready"
```

## Trying it locally

```bash
docker compose -f infra/docker-compose.yml up -d localstack

# Publish from your machine (through the topic)
cd backend
SQS_ENDPOINT_URL=http://localhost:4566 \
SNS_TOPIC_ARN=arn:aws:sns:us-west-2:000000000000:ticket-events \
python -c "from app.events import publish; print(publish('TicketCreated', {'ticket_id': 1}))"

# Look at the queues: TicketCreated is in both
docker compose -f infra/docker-compose.yml exec localstack \
  awslocal sqs receive-message --queue-url http://localhost:4566/000000000000/ticket-events
docker compose -f infra/docker-compose.yml exec localstack \
  awslocal sqs receive-message --queue-url http://localhost:4566/000000000000/ai-events

# Tests (the LocalStack tests are skipped when it isn't running)
pytest tests/test_event_publisher.py tests/test_event_publisher_localstack.py
pytest tests/test_notification_rules.py tests/test_notification_worker.py tests/test_notification_worker_localstack.py
```
