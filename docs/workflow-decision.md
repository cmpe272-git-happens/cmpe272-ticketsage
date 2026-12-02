# Workflow and Week 4 decision record

Decision record for issue #63. The outcome is at the end.

## Recommendation

- **Camunda:** use the Camunda approval branch when it is merged and passes the local end-to-end smoke test. Keep the fallback state machine as the production-safe path if Camunda is unavailable on the demo host.
- **Extras to present:** self-service KB answers, AI guardrails/human review, and queue resilience with SNS/SQS and a dead-letter queue. Mention the Camunda approval workflow only after it is deployed and verified; otherwise show the recorded manager-approval fallback.
- **Report ownership:** Navaneeth supplies database/API/workflow sections; Sukruti supplies AI/RAG and evaluation; Juilee owns introduction/UI/use cases and report assembly; Thanzeel owns architecture/deployment/CI/CD/observability and final editing.

## Acceptance checklist

- [ ] Team confirms the Camunda go/fallback decision.
- [ ] Team confirms at least three extras for the live demo.
- [ ] Team confirms report section owners and deadline.
- [ ] The final demo script names only features merged and verified on the demo environment.

## Outcome (Dec 1, 2026)

- The BPMN approval workflow shipped and was shown live on AWS. It runs on **Operaton 2.2** (the open-source continuation of Camunda 7, same REST API) because Camunda's images were removed from Docker Hub (PR #178). The in-app fallback stays in place for when the engine is down.
- Extras presented: self-service KB answers, the BPMN approval workflow with the Approvals page, the audit log page, AI guardrails with human review, duplicate warnings and feedback ratings, and the SNS/SQS resilience demo with dead-letter queues. Grafana runs locally only.
- The demo followed [demo-script.md](demo-script.md).
