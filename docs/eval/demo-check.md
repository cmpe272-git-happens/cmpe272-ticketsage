# Demo check: AI steps

Exact wording for the AI parts of the demo (`docs/PLAN.md` section 6) and what the real LLM returned, so the demo shows what the plan promises. For the demo script (#97).

Tested on Nov 26, 2026 with OpenAI `gpt-5.4-mini`, prompts `classify_v2` (#156) + `rag_v1`, self-service prompt `rag_self_service_v1` (#157), local KB (100 documents + 100 resolved tickets).

## Scenario 1: VPN after a password change

**Copy and paste the text; don't retype it.** Small wording changes can change the priority.

| Field | Value |
|---|---|
| Type | Incident |
| Title | `VPN not connecting after password change` |
| Description | `I changed my password this morning and since then the VPN client keeps saying authentication failed. I'm working from home and can't reach anything internal.` |

This is eval ticket EV-0001.

**Expected on screen**

1. **While the employee types (self-service, `POST /kb/suggest`):** a fix from KB-0001 (sign out of the VPN app, sign in with the new password, approve MFA, reconnect), ending with "If this doesn't help, submit the ticket."
2. **After submitting (AI panel):** **network / high / Network Ops**, with a suggested fix citing **KB-0001** (and similar past tickets RT-0001, RT-0002).

**What the LLM returned**

| Step | Result |
|---|---|
| Classification (EV-0001, every `classify_v2` run: OpenAI twice, Claude Haiku once) | network / high / Network Ops, confidence 0.95 |
| Suggested fix | "Most likely the VPN app is still using the old saved password. In the VPN app, click Disconnect, then go to Settings → Account → Sign out. Sign in again with your new password and approve the MFA prompt, then click Connect. …" (cites KB-0001, RT-0001, RT-0002) |
| Self-service (tested with the shorter wording below) | "Your VPN is likely still using your old saved password. In the VPN app, click Disconnect, then Settings → Account → Sign out. Sign in again with your new password and approve the MFA prompt, then click Connect. … If this doesn't help, submit the ticket." (cites KB-0001) |

**Keep the last sentence.** With the shorter seed wording ("The VPN client rejects my login since I changed my password this morning.", `demo_seed.py`), the AI says **network / medium / Network Ops**. That's correct under the priority policy (KB-0020: high means the person can't work, medium means work is slowed), because the text doesn't say the person is blocked. "I'm working from home and can't reach anything internal" is what makes it high, and it shows the audience that the AI reads impact, not just keywords. If medium appears anyway, the agent can override it, which also demos the human decision.

## Scenario 3: service request with approval

| Field | Value |
|---|---|
| Type | Request |
| Title | `Need access to Salesforce` |
| Description | `I've joined the sales team and need access to Salesforce for my customer accounts.` |

**What the LLM returned:** **access / low / Identity & Access** (confidence 0.98). Suggested fix: "Most likely this is a standard Salesforce access request. A manager approval is needed, and Identity & Access then creates the Salesforce account through SSO. …" (cites past tickets RT-0023, RT-0024 and KB-0073).

## Needed before the rehearsal

| What | Why |
|---|---|
| Merge #156 (`classify_v2`) | `main` still uses `classify_v1`, which routes the VPN ticket to Identity & Access |
| Merge #155 (AI worker) | Runs the AI on new tickets; without it the AI panel stays empty |
| Merge #154 (SNS fan-out) and update the AWS stack, set `SNS_TOPIC_ARN` | The worker gets new tickets within a second; without it, its safety net picks them up within about a minute |
| Merge #157 (`/kb/suggest`) and Juilee's form (#56) | Self-service while typing |
| AWS `.env`: `LLM_PROVIDER=openai`, `OPENAI_API_KEY`, `LLM_MODEL_CLASSIFY=gpt-5.4-mini`, `LLM_MODEL_RAG=gpt-5.4-mini`, `VITE_USE_MOCK_API=false` | Otherwise the AI runs with the fake model or the site shows mock data |
| `alembic upgrade head` and the KB ingest after deploying | Tables and KB search |
| Type the tickets live; don't use the seed VPN ticket | Seed tickets get no AI suggestion unless `python -m app.workers.ai --backfill` is run, and their wording gives medium |

## Rehearse on AWS

LLM answers vary slightly between runs, so run both tickets once on the deployed app during the rehearsal (#102). Each ticket costs about 2 LLM calls (well under a cent).
