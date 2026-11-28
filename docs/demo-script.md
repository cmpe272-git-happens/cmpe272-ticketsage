# Demo script

The final demo for Tue Dec 1: who presents what, the timing, and the exact clicks and inputs. It follows the three scenarios in [PLAN.md](PLAN.md) section 6 and uses the AI wording tested in [eval/demo-check.md](eval/demo-check.md). Use it for the demo video (Sat Nov 28), both rehearsals and the live demo.

**Length:** 9 minutes, plus 1 minute of slack. **App:** the AWS deployment (`AppUrl` output of the CloudFormation stack; API docs at `<AppUrl>/api/docs`). **Backup:** the same steps on a laptop with Docker Compose (see [Laptop backup](#laptop-backup)), then the recorded video.

Every step below was clicked through on a local Docker Compose stack on Nov 26 (`main` at `2dada5c`, seeded with `seed.py --demo`). Button and label names are copied from the UI.

**Nov 27 update:** parts 1, 3 and 4 now use features merged since: self-service answers (#162), the audit log page (#163), the Camunda approval process (#168–#171) and the Approvals page (#193). Those steps were checked on a local backend with the demo seed, with the Approvals page tested on the in-app fallback (engine down), not yet with Operaton running or on AWS. Check them in the first run-through.

## Presenters and timing

| # | Part | Presenter | Time | Ends at |
|---|---|---|---|---|
| 0 | Intro and architecture (slide) | Thanzeel | 1:00 | 1:00 |
| 1 | Employee reports a VPN problem | Juilee | 1:15 | 2:15 |
| 2 | AI triage on the ticket | Sukruti | 1:15 | 3:30 |
| 3 | Agent works and resolves it; audit trail | Navaneeth | 1:30 | 5:00 |
| 4 | Service request with manager approval | Navaneeth | 1:15 | 6:15 |
| 5 | SLA and the admin dashboard | Juilee | 0:45 | 7:00 |
| 6 | Async events, resilience, CI/CD | Thanzeel | 1:30 | 8:30 |
| 7 | Wrap-up: extras and enterprise concepts | Thanzeel | 0:30 | 9:00 |

One person drives the laptop for the whole demo (Thanzeel), and the presenter of each part talks. Fewer hand-offs on the keyboard means fewer mistakes.

## Before the demo (1 hour before; #107)

1. On the instance (EC2 console → `ticketsage` → **Connect** → **Session Manager**; `sudo su - ec2-user`):
   ```bash
   cd ~/cmpe272-ticketsage
   dc ps                                    # every service "Up"; backend, db, frontend, camunda healthy
   dc exec backend python seed.py --demo --reset   # fresh demo tickets and SLA timers
   ```
   The reset makes SLA timers start now: two tickets are breached, four are past 80% and one more crosses 80% about six minutes later.
2. Check `<AppUrl>/api/health` returns `{"status": "ok", "database": "ok"}`.
3. Check `.env` on the instance has a real LLM (`LLM_PROVIDER=openai`, `OPENAI_API_KEY`, `LLM_MODEL_CLASSIFY` and `LLM_MODEL_RAG` = `gpt-5.4-mini`) and `VITE_USE_MOCK_API=false`. With `LLM_PROVIDER=fake` the AI panel says "(Demo answer, no LLM used.)".
4. Open **four separate browser profiles** (the login is kept per browser profile, so tabs in one window share it), each signed in at `<AppUrl>/login` with password `ticketsage`:

   | Window | Persona | Email | Lands on |
   |---|---|---|---|
   | A | Priya Patel, employee | `priya.patel@ticketsage.local` | My tickets |
   | B | Sam Rivera, agent (Network Ops) | `sam.rivera@ticketsage.local` | Queue |
   | C | Jordan Lee, agent (Identity & Access) | `jordan.lee@ticketsage.local` | Queue |
   | D | Morgan Blake, IT manager (admin) | `morgan.blake@ticketsage.local` | Dashboard |

   Sign-ins last 60 minutes, so sign in no earlier than an hour before. Morgan's menu should show **Approvals**; if it doesn't, the deployed build is older than #193.
5. Keep a fifth tab with the Session Manager terminal open (part 6), and a tab with the repo's **Actions** page on GitHub (latest green CI run).
6. Keep the two ticket texts below in a text file to paste. **Paste, don't retype them**: small wording changes can change the AI's priority.

## 0. Intro and architecture (Thanzeel, 1:00)

On the architecture slide:

> "TicketSage is an IT service desk where AI does the first triage and people make the decisions. A React app talks to a FastAPI **REST API**. Postgres with pgvector stores tickets and the knowledge base. Every ticket change is published as an event to **Amazon SNS and SQS**, and independent workers react to it: one writes notifications, one runs the AI triage. It all runs on **AWS**, deployed through GitHub Actions **CI**."

## 1. Employee reports a VPN problem (Juilee, 1:15)

Window A (Priya).

1. Click **New ticket**.
2. Choose **Something is broken**.
3. Paste into **Title**: `VPN not connecting after password change`
4. Paste into **Description**:
   `I changed my password this morning and since then the VPN client keeps saying authentication failed. I'm working from home and can't reach anything internal.`
5. About a second later, **Try this first** appears under the description, citing the VPN article (expected KB-0001). Don't click **That fixed it**: it goes back to My tickets without filing the ticket. Say: "Before she submits, TicketSage suggests a fix from the knowledge base. If it works, she clicks That fixed it and no ticket is filed. Priya has already tried it, so she submits."
6. Leave **Category** and **Priority** on "Let TicketSage decide". Say: "Employees don't need to know our categories or support groups. The AI works them out."
7. Click **Submit ticket**. The banner says "Ticket INC-… was submitted." **Read the number out loud**; the agent needs it next. The list shows it as **Pending triage**.

> Say: "This was a **REST** call. Saving the ticket also published a `TicketCreated` **event**. The API didn't wait for the AI; the AI worker picked the event up from its own queue."

## 2. AI triage on the ticket (Sukruti, 1:15)

Window B (Sam). Refresh the queue.

1. In **Show**, choose **Not routed to a group**. (New tickets sit at the bottom of "All open tickets", because the queue sorts by SLA and they don't have one yet.)
2. Click the ticket number from part 1.
3. Point at the **AI triage** panel. Expected: **Network & VPN / High / Network Ops**, confidence about 95%, and a **Suggested fix** citing **KB-0001** and past tickets **RT-0001**, **RT-0002**.

> Say: "The worker classified the ticket with an LLM and then ran **RAG**: it searched our 100 knowledge-base articles and 100 resolved tickets by vector similarity, and wrote the fix only from what it found. Every source is cited with its match score. Note the priority: it's High because the description says she can't reach anything internal. The AI reads impact, not just keywords. Below the buttons you can see the model and the prompt version; both are stored for the audit."

If the panel shows a spinner ("AI is analysing this ticket"), wait a few seconds; it polls. If it says **Medium**, use it: "The agent can disagree", click **Override**, set Priority to High and save. That shows the human decision instead.

Only if PR #194 (duplicate warning and Helpful / Not helpful) is merged and deployed: click **Helpful** under the suggestion. Say: "Agents rate every suggestion, so we can compare prompts."

## 3. Agent works and resolves it (Navaneeth, 1:30)

Still window B.

1. Click **Accept suggestion**. The panel shows "Accepted by you on …", and **Details** now shows Category, Support group and an **SLA due** time.
2. In **Actions**, click **Assign to me**, then **Start work**. Say: "These buttons only offer transitions the **lifecycle state machine** allows, and only agents and admins see them. That's **RBAC**, enforced in the API too: Priya gets a 403 if she tries."
3. In **Add a comment**, paste: `Your VPN app was still using the old saved password. Sign out of the VPN app, sign in with the new password and approve MFA (KB-0001).` Click **Add comment**.
4. Click **Resolve**. The status badge turns **Resolved** and the SLA badge says **SLA met**.
5. Switch to window A (Priya) and click the **bell**: "Your ticket … was resolved", plus the assignment and comment notifications. Say: "These came from the notification worker, through the queue, not from the API."
6. **Audit trail.** Window D (Morgan): **Audit log** → **Ticket number**: the INC from part 1 → **Filter**. (Admins also get a **View audit trail** link on the ticket page.) Newest first, it lists **Created the ticket** (Priya), **AI suggested a triage** (AI), **Accepted the AI suggestion** (Sam), then **Assigned the ticket**, **Changed the status** and **Added a comment**. Say: "Every AI action and every human decision is **auditable**: who, what and when, with the model and prompt version in the details."

## 4. Service request with manager approval (Navaneeth, 1:15)

1. Window A (Priya): **New ticket** → **I need something** → Title `Need access to Salesforce`, Description `I've joined the sales team and need access to Salesforce for my customer accounts.` → **Submit ticket**.
2. Window C (Jordan): **Show** → **Not routed to a group** → open the REQ. Expected AI: **Account & access / Low / Identity & Access**, citing past tickets RT-0023, RT-0024 and KB-0073. Click **Accept suggestion**, then **Assign to me**.
3. Approval. Window D (Morgan): **Approvals** → the REQ under **Waiting for approval (1)** → **Note for the record**: `Approved. Sales needs Salesforce for customer accounts.` → **Approve**. The card moves to **Decided**.
   - Say: "Software access needs a manager's approval. Submitting the request started a **BPMN** approval process in Camunda. Morgan's note completes its manager task and goes into the audit log."
   - The note is required; **Approve** with an empty note shows an error. The REQ page shows the same **Manager approval** box to Priya and to the agents.
4. Window C (Jordan): refresh, **Start work** → comment `Salesforce account created through SSO.` → **Add comment** → **Resolve** → **Close**.

## 5. SLA and the admin dashboard (Juilee, 0:45)

1. Window B or C, **Show** → **All open tickets**. Point at the top: the summary line ("… open · 2 SLA breached · 5 due soon") and the red **SLA breached** badges. Say: "The queue sorts by SLA urgency. Each priority has a resolution target (critical 2 h, high 8 h, medium 24 h, low 72 h)."
2. Window D (Morgan): **Dashboard**. Show **Open tickets**, **SLA breaches**, **Tickets by status** and **Tickets by priority**.

Don't point at **AI acceptance rate**: the API still returns 0% for it (`GET /tickets/stats`), even after accepts. If someone asks, the accept/override data is in `ai_suggestions` and the audit log.

## 6. Async events, resilience, CI/CD (Thanzeel, 1:30)

Session Manager tab.

1. Stop the notification worker:
   ```bash
   dc stop notification-worker
   ```
2. Window A (Priya): create a quick ticket, Title `Monitor flickers`, Description `My second monitor flickers every few seconds.` → **Submit ticket**. Say: "The API still works. The event is waiting in **SQS**."
3. Start the worker and watch it catch up:
   ```bash
   dc start notification-worker && dc logs -f --since 1m notification-worker
   ```
   Within a few seconds it logs the waiting event, and Priya's bell shows "We received your ticket … Monitor flickers". Press Ctrl+C to stop following the log.
   > Say: "This is the **resilience** demo: workers are decoupled by the queue, so one can be down without losing events. A message that fails three times goes to a **dead-letter queue** instead of blocking the others."
4. GitHub tab: the latest green **CI** run (backend ruff + pytest against Postgres with pgvector; frontend lint, type check, Vitest and build), then the **Deploy** run after it. Say: "Every pull request runs this; nothing merges red. When CI passes on main, GitHub Actions deploys that commit to AWS on its own: no SSH keys, no stored AWS keys, just a role that trusts our main branch." (Only once the deploy is set up, infra/aws/README.md section 4; until then show CI only.)

**Not built, so don't show:** Grafana (#47, #76). If it merges before Dec 1, add 30 seconds here for the Grafana dashboard. For observability today, mention `/api/health`, the JSON logs (every request has an `X-Request-ID`; each AI call logs model, tokens and latency), the Prometheus metrics at `/metrics` (local only; on AWS they are not public) and the audit log.

## 7. Wrap-up (Thanzeel, 0:30)

> "To recap the enterprise concepts you saw: **REST** APIs, **async messaging** with SNS and SQS, **RAG** with cited sources, **RBAC** and a lifecycle state machine, a full **audit** trail, **CI/CD** with GitHub Actions on **AWS**, and **resilience** through queues and dead-letter queues. The extras: self-service answers before a ticket is filed, the Camunda approval flow with an Approvals page, the audit log page, AI guardrails (the AI flags low-confidence answers for human review) and the resilience demo. Thank you; happy to take questions."

Name the extras that are actually merged on the day; check against [PLAN.md](PLAN.md) section 3 "Extras". On Nov 27: self-service answers (#56) and Camunda (#57) are merged; duplicate detection (#70) and feedback buttons (#73) have their backend merged and their UI in PR #194 (add "duplicate warnings and Helpful / Not helpful ratings" if it merges); Grafana (#76) isn't built.

## If something goes wrong

| Problem | Do this |
|---|---|
| AI panel stays "AI is analysing this ticket" for more than 30 s | Keep talking, refresh once. If still nothing: `dc logs --tail 20 ai-worker`. Fall back to the seeded ticket **INC-5006** "Wi-Fi drops every few minutes in building B" (Sam's, already assigned) to show the lifecycle, and show the AI in the video |
| AI says "AI suggestion unavailable" | LLM key or credit problem. Triage by hand with the **Triage** form and **Save triage**, and say the AI is optional by design: agents can always triage manually |
| The REQ says "The workflow engine was unavailable when this was raised, so TicketSage tracks this approval itself." | Camunda was down when the request was filed. Carry on: the Approvals page works the same way. Before the next run: `dc restart camunda camunda-worker` |
| A page says "Could not load …" or you're sent to the login page | The sign-in expired (60 min). Sign in again in that window |
| The whole site is down | Switch to the laptop backup; if that fails too, play the video |
| A step runs long | Skip part 5 (SLA); it's the least important for points |

## Laptop backup

On a laptop with Docker, from the repo root, the morning of the demo (#108):

```bash
docker compose -f infra/docker-compose.yml up --build -d
docker compose -f infra/docker-compose.yml exec backend python seed.py --demo --reset
docker compose -f infra/docker-compose.yml exec backend python -m app.kb.ingest --prune
```

Set the LLM settings from "Before the demo" step 3 in `.env` first. The app is at http://localhost:5173. In part 6, use `docker compose -f infra/docker-compose.yml` wherever the script says `dc`.

## Known gaps on `main` (Nov 27)

These change what the script can show. Each is worked around above; fixing any of them lets the script do more. Camunda approval, self-service answers and the audit log page were gaps on Nov 26 and are now in the script.

| Gap | Effect on the demo | Issue |
|---|---|---|
| Duplicate warning and Helpful / Not helpful buttons not merged yet | Part 2's rating step only if PR #194 merges | #75 |
| `ai_acceptance_rate` is always 0 in `GET /tickets/stats` | Don't point at that dashboard tile (part 5) | #160 |
| SLA monitor has no scheduled runner | No live `SLAWarning` notifications; the SLA badges and the breach count (from the seed) still show | #42 follow-up |
| No Grafana yet (`/metrics` and JSON logs exist, #43) | Observability is described, not shown on a dashboard | #47, #76 |
| Notifications and requester show ids ("ticket #28", "Employee #10") instead of numbers and names | Cosmetic; read the ticket number from the banner | none |
