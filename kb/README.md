# Knowledge base

Articles the AI searches to suggest fixes (RAG). Each file is one article. They're loaded into
Postgres by `python -m app.kb.ingest` (see [`backend/app/kb/`](../backend/app/kb/)).

| Folder | What goes there | Audience |
|---|---|---|
| `guides/` | How to fix a problem, written for employees | `everyone` |
| `policies/` | Rules, approvals and how to request things | `everyone` |
| `runbooks/` | Step-by-step procedures for IT agents | `agents` |
| `resolved_tickets.json` | Past tickets and how they were fixed (synthetic) | `agents` |

## Template

```markdown
---
id: KB-0051
title: Short title an employee would recognize
type: guide
audience: everyone
category: network
support_group: Network Ops
keywords: words, employees, actually, use
owner: Network Ops
last_reviewed: 2026-11-13
---

# Short title an employee would recognize

## Symptoms
## Cause
## Fix
## Still not working?
## Related
```

Policies use **Purpose → Rule → Who approves → How to request → Related**.
Runbooks use **When to use → Before you start → Steps → Escalate → Related**.

## Fields

| Field | Allowed values |
|---|---|
| `id` | `KB-` plus 4 digits, the next free number. Never reuse an id. |
| `type` | `guide` or `policy` |
| `audience` | `everyone` (employees, agents and admins) or `agents` (agents and admins only). Missing means `everyone`. |
| `category` | `access`, `software`, `hardware`, `network`, `email`, `cloud`, `security`, `other` (from [`backend/app/taxonomy.py`](../backend/app/taxonomy.py)) |
| `support_group` | `Network Ops`, `Service Desk`, `Cloud`, `Identity & Access` (from `SUPPORT_GROUPS` in `taxonomy.py`) |
| `keywords` | Comma-separated words people type in tickets |

The front matter is YAML. Unknown keys (typos), categories, audiences or support groups are
rejected when the docs are loaded, and the tests check that every category has at least 3 docs.

## Writing rules

- **One topic per article.** Split it if it covers two problems.
- **Short sections.** Each `##` section becomes one search chunk and must stay under about
  190 words (a test checks this). The `Related` section isn't searched.
- **Write the Symptoms the way employees describe them**, including the exact error text.
- **No personal data or secrets**: no real names, emails, phone numbers, passwords or internal URLs.
  The company in these docs is fictional. Ingestion masks anything it detects (see
  [`docs/data-classification.md`](../docs/data-classification.md)), and a test fails if any
  doc or resolved ticket contains detectable personal data.
- **Our own words.** Public help pages may be used as reference only; list them in your PR so
  they can be cited in the report.
- **Use `agents` for anything that would help someone attack an account** (identity
  checks, admin consoles, unlocking or resetting other people's access).

## Resolved tickets

`resolved_tickets.json` holds past tickets so the AI can say "a similar ticket was fixed by …".
Each one is loaded as one agents-only KB document. They're synthetic: no real people or data.

```json
{
  "id": "RT-0101",
  "type": "incident",
  "title": "Short summary of the problem",
  "description": "What the user wrote, in their words",
  "resolution": "What the agent did to fix it",
  "category": "network",
  "priority": "high",
  "support_group": "Network Ops",
  "kb_refs": ["KB-0001"],
  "resolved_in_hours": 1.5
}
```

- `id` is `RT-` plus 4 digits. Tickets added later by the feedback loop use a different prefix,
  so `--prune` never removes them.
- `type` is `incident` or `request`; `category`, `priority` and `support_group` use the same
  values as KB docs. `kb_refs` must point to existing KB docs.
- Tests check the values, that every category has at least 5 tickets, and that no email
  addresses or phone numbers slipped in.
- **Never copy these into the evaluation set.** Evaluation tickets must be new problems, or the
  accuracy numbers will be too high.

## Who sees what

Search always runs as a role. **Employees** only get `audience: everyone` documents;
**agents and admins** also get `agents` documents and resolved tickets. The filter runs inside
the database query, so hidden documents never reach the AI either.

```bash
python -m app.kb.ingest --query "Need access to Salesforce" --role employee
python -m app.kb.ingest --query "Need access to Salesforce" --role agent
```

## First-time setup

```bash
cd backend
alembic upgrade head                             # creates the KB tables (and all others)
python -m app.kb.ingest                          # loads kb/ into the database
```

## After you change the KB

```bash
cd backend
python -m pytest tests/test_chunking.py          # checks every doc
python -m app.kb.ingest                          # adds new and changed docs; skips unchanged ones
python -m app.kb.ingest --prune                  # also needed after deleting or renaming a doc
```

`--prune` removes guides and policies that are no longer in `kb/`, and `RT-` tickets that are no
longer in `resolved_tickets.json`. It never removes feedback-loop tickets, refuses to run if no
docs were found, and leaves tickets alone if the JSON file is missing.
