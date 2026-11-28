# AI suggestions API (contract v1)

How the frontend gets AI triage results, accepts or overrides them, and asks for self-service answers.

- **Status:** `GET /tickets/{ticket_id}/ai-suggestion` (#45) and accept / override (#49) are live. Suggestions are created by the AI worker (#41). `POST /kb/suggest` and thumbs up / down feedback (#73) are live.
- **Source of truth in code:** `backend/app/ai/schemas.py` (Pydantic) and `backend/app/taxonomy.py` (shared values). A test checks that every example on this page is valid against those models.
- **Owner:** Sukruti. Questions or changes: comment on #40.

---

## Shared values

These are the same as the frontend (`frontend/src/api/types.ts`); a test fails if they drift apart.

| Field | Values |
|---|---|
| `category` | `access`, `software`, `hardware`, `network`, `email`, `cloud`, `security`, `other` |
| `priority` | `low`, `medium`, `high`, `critical` |
| `status` (AI suggestion) | `pending`, `ready`, `needs_review`, `failed` |
| `status_reason` | `low_confidence`, `no_relevant_sources` (for `needs_review`); `llm_error`, `invalid_ai_output`, `timed_out`, `possible_prompt_injection` (for `failed`) |
| `decision` | `accepted`, `overridden` |

Support groups are rows in the `support_groups` table, so the AI returns `{ "id", "name" }` from the database, not a fixed list.

---

## AI suggestion states

```
ticket created ──▶ pending ──┬──▶ ready ─────────┐
                             ├──▶ needs_review ──┼──▶ agent accepts / overrides ──▶ decision set
                             └──▶ failed         │
                                  (llm_error, invalid_ai_output, timed_out,
                                   possible_prompt_injection)
```

| Status | What the AI panel shows |
|---|---|
| `pending` | "AI is analysing this ticket…" |
| `ready` | Suggestion with Accept / Override |
| `needs_review` | Suggestion with a warning and the `status_reason`; Accept / Override still allowed |
| `failed` | "AI suggestion unavailable" (the ticket is handled manually) |

**Timeout rule:** a suggestion still `pending` after **120 seconds** is returned as `failed` with `status_reason: "timed_out"`.

**Prompt-injection rule (#66):** ticket text that tries to give the AI instructions ("ignore all previous instructions", "reveal your system prompt", …) is **not sent to the LLM**. The suggestion is `failed` with `status_reason: "possible_prompt_injection"` and `prompt_version: "injection_filter_v1"`, and the agent triages the ticket by hand. `POST /kb/suggest` returns no answer with the same reason. The filter (`backend/app/ai/injection.py`) is one layer: rephrased attacks can get past it, so the prompts still fence the ticket as data, answers are still checked, and an agent still decides.

---

## Endpoints

| Method and path | Who can call it | Purpose | Used by |
|---|---|---|---|
| `GET /tickets/{ticket_id}/ai-suggestion` | agent, admin | Latest AI suggestion for a ticket | AI panel (#44, #51) |
| `POST /tickets/{ticket_id}/ai-suggestion/accept` | agent, admin | Apply the AI classification to the ticket | AI panel (#49, #51) |
| `POST /tickets/{ticket_id}/ai-suggestion/override` | agent, admin | Apply the agent's own values instead | AI panel (#49, #51) |
| `POST /tickets/similar` | any signed-in user | Likely duplicates while a ticket is typed (employees: only their own tickets) | Submit form (#75) |
| `GET /tickets/{ticket_id}/similar` | agent, admin, or the requester | Likely duplicates of a ticket | Ticket page (#75) |
| `POST /tickets/{ticket_id}/ai-suggestion/feedback` | agent, admin | Thumbs up or down on a suggestion | AI panel (#73) |
| `POST /kb/suggest` | any signed-in user | Self-service answer from **public** KB docs only | Submit form (#56) |

All endpoints need the bearer token. Wrong role → `403`. Errors use FastAPI's format: `{ "detail": "..." }`, or a list for `422` validation errors.

### `GET /tickets/{ticket_id}/ai-suggestion`

`200` with the suggestion; `404` if the AI hasn't been asked about this ticket.

- `resolution.sources` lists only the documents the answer cites (checked against the documents the AI was given), best match first.
- `resolution` is `null` when no KB document matched (`needs_review`, `no_relevant_sources`) or the answer step failed; the classification is still shown.
- `prompt_version` names both prompts, e.g. `classify_v1+rag_v1`.
- `feedback` is `{ "up", "down", "mine" }` for `ready` and `needs_review` suggestions (see below) and `null` otherwise. It's optional, so older clients can ignore it.

Ready:

<!-- example: AISuggestion -->
```json
{
  "id": 501,
  "ticket_id": 42,
  "status": "ready",
  "status_reason": null,
  "classification": {
    "category": "network",
    "priority": "high",
    "support_group": { "id": 1, "name": "Network Ops" },
    "confidence": 0.91
  },
  "resolution": {
    "answer": "Your VPN app still has your old password. Sign out of the VPN app, sign in with your new password, approve the MFA prompt and reconnect.",
    "sources": [
      { "doc_id": "KB-0001", "title": "VPN not connecting", "section": "Fix", "score": 0.72 },
      { "doc_id": "KB-0004", "title": "Password reset", "section": "Fix", "score": 0.49 }
    ]
  },
  "model": "claude-haiku",
  "prompt_version": "classify_v1+rag_v1",
  "created_at": "2026-11-12T18:04:11Z",
  "decision": null,
  "decided_by": null,
  "decided_at": null
}
```

Still working:

<!-- example: AISuggestion -->
```json
{
  "id": 502,
  "ticket_id": 43,
  "status": "pending",
  "status_reason": null,
  "classification": null,
  "resolution": null,
  "model": null,
  "prompt_version": null,
  "created_at": "2026-11-12T18:05:00Z",
  "decision": null,
  "decided_by": null,
  "decided_at": null
}
```

Needs review (no matching KB doc, so no suggested fix):

<!-- example: AISuggestion -->
```json
{
  "id": 503,
  "ticket_id": 44,
  "status": "needs_review",
  "status_reason": "no_relevant_sources",
  "classification": {
    "category": "other",
    "priority": "medium",
    "support_group": { "id": 2, "name": "Service Desk" },
    "confidence": 0.58
  },
  "resolution": null,
  "model": "claude-haiku",
  "prompt_version": "classify_v1+rag_v1",
  "created_at": "2026-11-12T18:06:30Z",
  "decision": null,
  "decided_by": null,
  "decided_at": null
}
```

Failed:

<!-- example: AISuggestion -->
```json
{
  "id": 504,
  "ticket_id": 45,
  "status": "failed",
  "status_reason": "timed_out",
  "classification": null,
  "resolution": null,
  "model": null,
  "prompt_version": null,
  "created_at": "2026-11-12T18:07:00Z",
  "decision": null,
  "decided_by": null,
  "decided_at": null
}
```

### `POST /tickets/{ticket_id}/ai-suggestion/accept`

<!-- example: AcceptRequest -->
```json
{ "suggestion_id": 501 }
```

`200` returns the updated suggestion, with the decision recorded:

<!-- example: AISuggestion -->
```json
{
  "id": 501,
  "ticket_id": 42,
  "status": "ready",
  "status_reason": null,
  "classification": {
    "category": "network",
    "priority": "high",
    "support_group": { "id": 1, "name": "Network Ops" },
    "confidence": 0.91
  },
  "resolution": null,
  "model": "claude-haiku",
  "prompt_version": "classify_v1+rag_v1",
  "created_at": "2026-11-12T18:04:11Z",
  "decision": "accepted",
  "decided_by": 7,
  "decided_at": "2026-11-12T18:10:42Z"
}
```

### `POST /tickets/{ticket_id}/ai-suggestion/override`

<!-- example: OverrideRequest -->
```json
{
  "suggestion_id": 501,
  "category": "access",
  "priority": "critical",
  "support_group_id": 4,
  "note": "Account is locked for the whole sales team, not a VPN issue."
}
```

`200` returns the updated suggestion with `"decision": "overridden"`. The suggestion keeps the AI's original values, so the audit log shows what the AI said and what the agent chose.

### Rules for accept and override

| Response | When |
|---|---|
| `409 Conflict` | `suggestion_id` isn't the ticket's latest suggestion, **or** the ticket's category, priority or group was changed after the suggestion was created (stale) |
| `409 Conflict` | The suggestion already has a decision (prevents double clicks and duplicate audit entries) |
| `409 Conflict` | The suggestion is `pending` or `failed` (including `timed_out`) |
| `422` | A value outside the shared lists, a `note` longer than 500 characters, or a `support_group_id` that doesn't exist |

Every accept and override writes an audit-log entry (`ai_suggestion.accepted` / `ai_suggestion.overridden`) with the AI values, the values applied, the ticket's previous values, the `note`, `model`, `prompt_version` and who decided.

- If the priority changes, the ticket's SLA due time is recalculated from when the ticket was created.
- If the group changes, a `TicketAssigned` event is sent (same as `PATCH /tickets/{id}`).
- The stale check reads the audit log: a `PATCH /tickets/{id}` that sent `category`, `priority` or `group_id`, or an earlier AI decision, after the suggestion was created.

### Duplicate tickets: `POST /tickets/similar` and `GET /tickets/{ticket_id}/similar`

Recent open tickets that look like the same problem (#70), by vector similarity: no LLM call. Body for `POST`: `{ "title": "...", "description": "..." }` (title 3 to 200 characters). Both return a list, best match first (at most 5):

```json
[
  { "id": 17, "number": "INC-1017", "title": "Can't sign in to SAP", "status": "assigned",
    "created_at": "2026-11-26T09:12:00Z", "score": 0.81 }
]
```

- **Duplicate** means a cosine similarity of **0.60 or more** with an open ticket from the last 30 days. The threshold was measured on `docs/eval/duplicate_pairs.json`: it caught 8 of 10 duplicate pairs with no false alarms.
- **Employees only see their own tickets** ("you already reported this"); agents and admins see all. `GET` returns `404` for a ticket the caller can't see, and `[]` for a ticket the AI worker hasn't embedded yet.
- Tickets are embedded by the AI worker (masked text, the KB's MiniLM model). `python -m app.workers.ai --embed-missing` embeds older open tickets (no LLM calls).
- Suggestions only: tickets are never merged or closed automatically.
### `POST /tickets/{ticket_id}/ai-suggestion/feedback`

Thumbs up or down from an agent, with an optional comment. Each agent has one vote per suggestion; voting again changes it.

<!-- example: FeedbackRequest -->
```json
{ "suggestion_id": 501, "rating": "down", "comment": "The fix is for Windows; this user is on a Mac." }
```

`200` returns the suggestion with the updated counts and the caller's own vote:

<!-- example: AISuggestion -->
```json
{
  "id": 501,
  "ticket_id": 42,
  "status": "ready",
  "status_reason": null,
  "classification": {
    "category": "network",
    "priority": "high",
    "support_group": { "id": 1, "name": "Network Ops" },
    "confidence": 0.91
  },
  "resolution": null,
  "model": "gpt-5.4-mini",
  "prompt_version": "classify_v2+rag_v1",
  "created_at": "2026-11-12T18:04:11Z",
  "decision": null,
  "decided_by": null,
  "decided_at": null,
  "feedback": { "up": 3, "down": 1, "mine": "down" }
}
```

| Response | When |
|---|---|
| `404` | The ticket doesn't exist |
| `409 Conflict` | The suggestion isn't this ticket's, or it is `pending` or `failed` (nothing to rate) |
| `422` | `rating` isn't `up` or `down`, or the `comment` is longer than 500 characters |

- Any suggestion of the ticket can be rated, not only the latest, and with or without a decision.
- Secrets in the comment (passwords, keys, card numbers) are masked before it is saved.
- Every vote writes an `ai_suggestion.feedback` audit entry with the rating, the previous rating, the comment, `model` and `prompt_version`, so ratings can be compared per prompt version.
- Employees can't rate or see feedback (`403`), like the rest of the AI panel.

### `POST /kb/suggest`

Self-service answers while an employee types a new ticket. Searches **only `public` KB documents**, so internal agent notes are never shown to employees.

<!-- example: SelfServiceRequest -->
```json
{ "text": "VPN keeps saying authentication failed since I changed my password" }
```

`200` with an answer:

<!-- example: SelfServiceAnswer -->
```json
{
  "answer": "Sign out of the VPN app and sign in again with your new password, then approve the MFA prompt.",
  "sources": [
    { "doc_id": "KB-0001", "title": "VPN not connecting", "section": "Fix", "score": 0.72 }
  ],
  "status_reason": null
}
```

`200` when nothing relevant is found. The form shows one quiet line, "No quick fix found in the knowledge base. Submit the ticket and the team will pick it up.", and lets the employee submit (for other reasons and errors it shows nothing):

<!-- example: SelfServiceAnswer -->
```json
{
  "answer": null,
  "sources": [],
  "status_reason": "no_relevant_sources"
}
```

`text` must be 10 to 2000 characters (`422` otherwise).

- **Only documents for everyone**, whoever calls it (agents too), so runbooks and past tickets never appear on the submit form.
- The text is masked first (including the caller's own name and username); nothing is stored, because no ticket exists yet.
- The answer is written **to the employee** ("you"), with the `rag_self_service_v1` prompt; the AI panel keeps the agent prompt `rag_v1`.
- `status_reason` without an answer: `no_relevant_sources` (nothing matched, or the sources weren't enough; no LLM call when nothing matched), `llm_error` / `invalid_ai_output` if the AI failed, or `timed_out` if the whole request (search and LLM, retries included) took longer than `SELF_SERVICE_TIMEOUT_SECONDS` (default 60). The form should just let the employee submit, as for `no_relevant_sources`.
- **Time limit:** at most 60 s per request, then `200` with `timed_out` (never a `500`). The form also stops waiting after 60 s, and **Submit is never disabled** by self-service.
- **Rate limit:** 10 requests per minute per user, then `429` with a `Retry-After` header. Each request can make one LLM call, so the form should only ask after the employee stops typing (for example 800 ms) and once the text is at least 10 characters.

### `POST /kb/suggest/solved`

"That fixed it" on the New ticket form (#186): the self-service answer solved the problem, so no ticket was needed. Any signed-in user; always recorded for the caller.

<!-- example: SelfServiceSolvedRequest -->
```json
{ "doc_ids": ["KB-0001"] }
```

`204` with no body. `doc_ids` are the articles the answer showed (at most 10, ids like `KB-0001`); `422` for anything else, so no ticket text can be sent.

- Saves one `self_service_events` row (user, doc ids, time) and an audit entry `self_service.solved` (`entity_type` `self_service`, details `{"doc_ids": [...]}`). **No ticket text is stored.**
- Every `POST /kb/suggest` that returns an answer is also counted (`kind` `shown`, doc ids only). No answer (`no_relevant_sources`, errors, timeouts, blocked text) is not counted.
- Rate limit: 10 per minute per user, separate from `/kb/suggest`.
- The form never waits for it or shows an error if it fails.
- `GET /tickets/stats` reports `self_service_shown`, `self_service_solved` and `deflection_rate` = solved ÷ shown (`docs/api.md`).

---

## Notes for the team

- **Juilee:** build the TypeScript types and MSW mocks from the examples above. Swagger at `/docs` will show the same models once the endpoints exist.
- **Navaneeth:** please import the categories and priorities from `backend/app/taxonomy.py` for the ticket models and seed data. The stale check needs to know when a ticket's category, priority or group last changed (for example an `updated_at` column or the status history).
- **SLA times** (resolution): critical 4 h, high 8 h, medium 24 h, low 72 h, as in the frontend mock and KB-0020. `sla_policies` seed data should use the same.
- **Triage SLA (#188):** the AI's suggested priority sets the ticket's **triage due time** (created + `response_minutes`: critical 15 min, high 1 h, medium 4 h, low 8 h; medium while the AI is pending or if it failed). It **never** sets the ticket's priority, category or group: only an agent's Accept, Override or triage does. Agents see the suggestion in the queue through `GET /tickets/triage-hints` (`docs/api.md`); employees never do.
