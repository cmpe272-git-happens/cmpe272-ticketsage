# TicketSage documentation

A guide to this folder. The **reference** docs describe the final code on `main` (v1.0, Dec 2, 2026). The **project records** are kept as they were written during the project, so they describe plans and status at their own date, not the final state.

## Reference (current)

| Doc | What it covers |
|---|---|
| [architecture.md](architecture.md) | Components, request flow, lifecycle and RBAC, events, AI and RAG, data model, AWS deployment, CI/CD, observability |
| [api.md](api.md) | REST API: tickets, comments, approvals, audit log, SLA rules, dashboard stats, seed accounts |
| [ai-api.md](ai-api.md) | AI endpoints: suggestions, accept / override, feedback, similar tickets, self-service answers, guardrails |
| [events.md](events.md) | Event envelope and types, SNS → SQS fan-out, the notification and AI workers |
| [data-classification.md](data-classification.md) | How personal data and secrets are classified and masked |
| [eval/](eval/README.md) | AI evaluation: labelled tickets, results per model and prompt, prompt-injection and duplicate tests |
| [test-results/](test-results/README.md) | Final test totals and screenshots of passing runs |
| [testing/NAVANEETH_TEST_REPORT.md](testing/NAVANEETH_TEST_REPORT.md) | Independent test and security review |
| [../infra/aws/README.md](../infra/aws/README.md) | AWS deployment guide (CloudFormation, deploy workflow, backups) |
| [../infra/observability/README.md](../infra/observability/README.md) | Prometheus and Grafana (local, Compose `observability` profile) |
| [../security-audit/](../security-audit/) | Security audit: architecture, threat model, endpoint inventory |

## Demo and presentation (Dec 1, 2026)

| Doc | What it covers |
|---|---|
| [demo-script.md](demo-script.md) | The nine-minute live demo: presenters, clicks, inputs and fallbacks |
| [eval/demo-check.md](eval/demo-check.md) | The demo ticket wording, checked against the real LLM |
| [laptop-backup-checklist.md](laptop-backup-checklist.md) | Running the demo on a laptop with Docker Compose |
| [presentation-checklist.md](presentation-checklist.md) | Hand-off notes for the presenters |
| [slides/](slides/) | Slide notes per section and the team deck (`ticketsage-team-deck.pptx`) |
| [slides-navaneeth.md](slides-navaneeth.md), [report-navaneeth.md](report-navaneeth.md), [report-sukruti.md](report-sukruti.md) | Team members' slide and report sections |
| [screenshots/](screenshots/) | UI screenshots |

## Project records (historical)

| Doc | What it covers |
|---|---|
| [PLAN.md](PLAN.md) | The original project plan: scope, task split, database design, timeline, rubric mapping |
| [WEEK1.md](WEEK1.md) to [WEEK5.md](WEEK5.md) | Week-by-week task lists the GitHub issues were created from |
| [PROGRESS.md](PROGRESS.md) | Team progress report of Nov 7, 2026 |
| [wireframes.md](wireframes.md) | Week 1 UI wireframes |
| [workflow-decision.md](workflow-decision.md) | The workflow-engine and extras decision (#63) and its outcome |

Where a project record differs from the code, the reference docs and the root [README](../README.md) are correct. The main changes since the plan: Operaton replaced Camunda (Camunda's images left Docker Hub), events go through SNS fanning out to SQS, Grafana runs locally only, and the SLA monitor has no scheduled runner.
