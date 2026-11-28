# Juilee slides: user interface and use cases

Slide-ready contents for the team deck (#95, for #96 and #101), in the same format as `docs/slides/platform.md` and `docs/slides-navaneeth.md`. Each slide has a suggested visual, the bullets and a short speaker note. All screenshots are the real backend with the demo seed data, in `docs/screenshots/ui-*.png`.

## Slide 1 — One app, three workspaces

**Visual:** three screenshots side by side: `ui-my-tickets.png` (employee), `ui-queue.png` (agent), `ui-dashboard.png` (admin).

- Every role signs in to the same React app and lands on its own home page with its own menu
- **Employee:** raises an incident or a service request in plain words, follows it in My tickets, and gets notified as it moves
- **Support agent:** works a queue sorted by SLA, triages with the AI's help, replies and resolves
- **Admin (IT manager):** dashboard, approvals and the audit log
- The API enforces the same rules: a wrong role gets a `403`, someone else's ticket a `404`

**Speaker note:** "TicketSage is one app with three workspaces. Priya the employee only ever sees her own tickets. Sam the agent works a queue. Morgan the IT manager sees the dashboard, approves requests and can audit everything. The menus are a convenience; the backend enforces the same role rules."

## Slide 2 — Agents see the most urgent ticket first

**Visual:** `ui-queue.png`.

- Open tickets sorted by SLA deadline, so breached tickets rise to the top
- Badges show each ticket on track, due soon or breached; the summary line counts them
- Views: all open tickets, not yet routed, assigned to me, or one support group's queue
- A ticket page has the lifecycle buttons (assign, start, resolve, close, escalate), triage, replies and internal notes

**Speaker note:** "The queue is the agent's home page. It sorts by SLA deadline, so the two breached tickets are at the top, then the ones due soon. Internal notes stay with the team and are never shown to the requester."

## Slide 3 — The AI suggests; the agent decides

**Visual:** `ui-ai-panel.png`, or `ui-ai-feedback-duplicates.png` to also show the rating buttons and possible duplicates.

- The AI panel shows the suggested category, priority and support group, a confidence score, and a fix with the cited knowledge-base article or past ticket
- **Accept** applies it; **Override** keeps the agent's own values and a note
- **Helpful / Not helpful** ratings, with an optional "what was wrong" note, so prompts can be compared
- **Possible duplicates:** open tickets from the last 30 days that look like the same problem; nothing is merged automatically
- The suggestion, model, prompt version, sources, the agent's decision and every rating go to the audit log

**Speaker note:** "When a ticket arrives, the AI worker classifies it and drafts a fix from the knowledge base, citing its sources. It never changes the ticket by itself: the agent accepts or overrides, and can rate the suggestion. That is the human-in-the-loop design: AI augments the support engineer rather than replacing their judgment."

## Slide 4 — Fewer tickets: self-service and duplicate warnings

**Visual:** `ui-self-service.png` and `ui-duplicate-warning.png` side by side.

- While an employee describes the problem, the form suggests a fix from the public knowledge base: **Try this first**, with the cited article
- **That fixed it** goes back to My tickets without creating a ticket (ticket deflection)
- If the employee has already reported something similar, the form says so and links to that open ticket
- No answer, no match or an error shows nothing, so neither ever blocks submitting

**Speaker note:** "The cheapest ticket is the one that's never filed. As Priya types 'VPN authentication failed', TicketSage suggests the fix from our VPN article. If it works, she clicks 'That fixed it' and no ticket is created. If she types something she already reported, like the Wi-Fi in building B, it points her to her open ticket instead of opening a duplicate."

## Slide 5 — Manager approval and a full audit trail

**Visual:** `ui-approvals.png` and `ui-audit-trail.png`.

- Service requests start an approval workflow (Camunda/Operaton BPMN, or an in-app fallback when the engine is down)
- The IT manager's **Approvals** page lists waiting requests, oldest first; approve or reject each with a required note
- Every service request page shows where its approval stands, for the requester and the agents
- The **Audit log** lists every ticket change, AI suggestion, decision and approval: who, what and when, filterable by ticket, person, or people versus AI
- Each ticket page links admins straight to that ticket's trail

**Speaker note:** "Software access needs a manager's approval. Morgan opens Approvals, reads the request and approves it with a note. The note completes the BPMN task and lands in the audit log, next to the AI's suggestion and the agent's decisions. So for any ticket we can show exactly what the AI proposed, who decided what, and when."
