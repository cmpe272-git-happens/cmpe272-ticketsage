# Workflow and Week 4 decision record

This is a decision draft for issue #63 and should be confirmed by the team in the next sync.

## Recommendation

- **Camunda:** use the Camunda approval branch when it is merged and passes the local end-to-end smoke test. Keep the fallback state machine as the production-safe path if Camunda is unavailable on the demo host.
- **Extras to present:** self-service KB answers, AI guardrails/human review, and queue resilience with SNS/SQS and a dead-letter queue. Mention the Camunda approval workflow only after it is deployed and verified; otherwise show the recorded manager-approval fallback.
- **Report ownership:** Navaneeth supplies database/API/workflow sections; Sukruti supplies AI/RAG and evaluation; Juilee owns introduction/UI/use cases and report assembly; Thanzeel owns architecture/deployment/CI/CD/observability and final editing.

## Acceptance checklist

- [ ] Team confirms the Camunda go/fallback decision.
- [ ] Team confirms at least three extras for the live demo.
- [ ] Team confirms report section owners and deadline.
- [ ] The final demo script names only features merged and verified on the demo environment.
