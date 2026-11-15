# Knowledge base

Articles the AI searches to suggest fixes (RAG). Each file is one article. They're loaded into
Postgres by `python -m app.kb.ingest` (see [`backend/app/kb/`](../backend/app/kb/)).

| Folder | What goes there | Audience |
|---|---|---|
| `guides/` | How to fix a problem, written for employees | `everyone` |
| `policies/` | Rules, approvals and how to request things | `everyone` |
| `runbooks/` | Step-by-step procedures for IT agents | `agents` |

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
| `support_group` | `Network Ops`, `Service Desk`, `Cloud`, `Identity & Access` |
| `keywords` | Comma-separated words people type in tickets |

Unknown categories or audiences are rejected when the docs are loaded, and the tests check
that every category has at least 3 docs.

## Writing rules

- **One topic per article.** Split it if it covers two problems.
- **Short sections.** Each `##` section becomes one search chunk and must stay under about
  190 words (a test checks this). The `Related` section isn't searched.
- **Write the Symptoms the way employees describe them**, including the exact error text.
- **No personal data or secrets**: no real names, emails, phone numbers, passwords or internal URLs.
  The company in these docs is fictional.
- **Our own words.** Public help pages may be used as reference only; list them in your PR so
  they can be cited in the report.
- **Use `agents` for anything that would help someone attack an account** (identity
  checks, admin consoles, unlocking or resetting other people's access).

## After you change the KB

```bash
cd backend
python -m pytest tests/test_chunking.py          # checks every doc
python -m app.kb.ingest                          # adds new and changed docs
python -m app.kb.ingest --prune                  # also needed after deleting or renaming a doc
```

`--prune` removes guides and policies that are no longer in `kb/`. It never removes
documents that came from elsewhere (such as resolved tickets), and it refuses to run if no
docs were found.
