# Team deck: first draft (#96)

The presentation deck is [`ticketsage-team-deck.pptx`](ticketsage-team-deck.pptx): 24 slides, 16:9, built from each owner's slide file. Every slide has speaker notes that start with "Presenter: …".

## Slide order

| # | Section | Slide | Presenter | Source |
|---|---|---|---|---|
| 1 | Intro | TicketSage: the AI suggests, a person decides | [name] | README overview |
| 2 | Intro | IT service desks re-solve the same problems by hand | [name] | README overview |
| 3 | Intro | Goals: triage, grounded fixes, workflow, trust | [name] | README features, PLAN rubric |
| 4 | Architecture | One Compose stack, on a laptop and on AWS | Thanzeel | `platform.md` slide 1 |
| 5 | Architecture | One database for an auditable service desk | Navaneeth | `slides-navaneeth.md` slide 1 |
| 6 | Architecture | REST API with role checks at the boundary | Navaneeth | `slides-navaneeth.md` slide 2 |
| 7 | Architecture | A clear lifecycle, plus manager approval for requests | Navaneeth | `slides-navaneeth.md` slide 3 |
| 8 | Features | One app, three workspaces | Juilee | `ui.md` slide 1 |
| 9 | Features | The most urgent ticket comes first | Juilee | `ui.md` slide 2 |
| 10 | Features | The AI suggests; the human support agent decides | Juilee | `ui.md` slide 3 |
| 11 | Features | Fewer tickets with self-service | Juilee | `ui.md` slide 4 |
| 12 | Features | Manager approval and a full audit trail | Juilee | `ui.md` slide 5 |
| 13 | AI | From a new ticket to a suggestion in seconds | Sukruti | `ai.md` slide 1 |
| 14 | AI | Answers come only from our own knowledge base | Sukruti | `ai.md` slide 2 |
| 15 | AI | Real LLM calls on tickets with known answers | Sukruti | `ai.md` slide 3 |
| 16 | AI | A better prompt took us from 59% to 83% | Sukruti | `ai.md` slide 4 |
| 17 | AI | Built so a wrong AI answer can't do damage | Sukruti | `ai.md` slide 5 |
| 18 | Enterprise | Every PR tested, every merge deployed | Thanzeel | `platform.md` slide 2 |
| 19 | Enterprise | We can see it, trace it, and it survives failures | Thanzeel | `platform.md` slide 3 |
| 20 | Enterprise | Where each enterprise concept lives (and when the demo shows it) | [name] | PLAN rubric |
| 21 | Demo | One ticket, three people: Priya → Sam → Morgan | [demo driver] | `docs/demo-script.md`, `docs/eval/demo-check.md` |
| 22 | Wrap-up | What we delivered | [name] | README features |
| 23 | Wrap-up | Lessons learned | [name] | team |
| 24 | Wrap-up | Thank you · Questions | [name] | |

## Style

- One background for every content slide (off-white); light blue for the cover, demo and closing slides
- A section label above every title, written as `SECTION · TOPIC` (for example `AI · RAG`)
- Footer on every content slide: "TicketSage · Team Git Happens" and the page number
- Fonts: Space Grotesk for headings, Inter for text; one accent colour
- Every box (card, step, screenshot frame) has the same outline

## Still to fill in before the rehearsal

- [ ] Presenter for slides 1–3, 20, 22–24, and the demo driver for slide 21
- [ ] Slide 5: Navaneeth's ER diagram (from `docs/report-navaneeth.md`)
- [ ] Slide 19: a Grafana dashboard screenshot
- [ ] Slide 21: the live demo URL and the backup video link
- [ ] Slide 22: final backend and frontend test counts from the last CI run on `main`
- [ ] Slide 23: one lesson from each teammate

## Depends on

- Slides 8–12 use Juilee's screenshots from PR #195 (`docs/screenshots/ui-*.png`), not merged yet
- Slide 11 mentions the "no quick fix found" line and the deflection count, from PR #197 (not merged yet)
