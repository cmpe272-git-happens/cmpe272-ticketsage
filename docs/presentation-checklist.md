# Presentation handoff checklist

This checklist supported issue #109 for the Dec 1, 2026 presentation. The nine-minute sequence is [`docs/demo-script.md`](demo-script.md).

## Navaneeth’s speaking parts

- **Part 3, agent resolution — 1:30:** accept AI triage, assign, start work, comment, resolve, then explain RBAC, lifecycle transitions and audit history.
- **Part 4, service request approval — 1:15:** submit Salesforce access, show the manager approval path, explain the BPMN process on Operaton (Camunda 7 compatible) or the fallback approval state, then resolve and close.

## Before presenting

- Confirm PRs are merged and the live AWS app is on the latest `main`.
- Confirm the laptop backup checklist passes.
- Keep the demo script, seeded credentials and two ticket texts in a local text file.
- Have the recorded video ready as the final fallback.
- Rehearse the two Navaneeth sections without changing the ticket wording.

## Concepts to name aloud

REST, JWT/RBAC, lifecycle state machine, PostgreSQL/pgvector, BPMN approval on Operaton, SNS/SQS asynchronous events, RAG citations, audit log, SLA tracking and CI/CD.
