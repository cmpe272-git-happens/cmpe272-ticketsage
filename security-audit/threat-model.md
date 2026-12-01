# TicketSage security audit — Phase 1 threat model

This is a static STRIDE-oriented model. It identifies what should be verified; it does not
claim that a threat is exploitable. Findings use **hypothesis**, **condition**, and
**validation needed** language until authorized testing supplies evidence.

## Assets

| Asset | Impact if compromised |
|---|---|
| JWT signing secret and active tokens | Account impersonation and privilege escalation |
| User credentials and password hashes | Account takeover and privacy loss |
| Tickets, comments, KB documents, and AI content | Confidentiality, integrity, and data leakage |
| Audit log and workflow decisions | Loss of accountability or unauthorized approvals |
| Database, vector store, queues, and backups | Broad data and availability impact |
| LLM/provider credentials | Financial loss, provider abuse, and data exposure |
| CI/deployment credentials and cloud IAM | Supply-chain or infrastructure takeover |

## Actors

- Unauthenticated internet user probing public endpoints.
- Authenticated employee attempting to access another employee's ticket.
- Authenticated agent attempting to exceed queue or AI privileges.
- Compromised administrator account.
- Malicious or accidental ticket author supplying prompt-injection text.
- Compromised worker, provider, queue, database, or deployment host.
- Insider with repository or CI access.

## STRIDE by boundary

| Boundary | S/T/R/I/D/E concerns | Static controls observed | Validation needed |
|---|---|---|---|
| Browser -> Caddy | Spoofing, tampering, information disclosure, repudiation | HTTPS is configured through Caddy when a real site address is used; request IDs are returned | Confirm TLS redirect, cookie/token storage, security headers, cache behavior, and production hostname policy |
| Caddy -> FastAPI | Tampering, information disclosure, denial of service | `/api/*` proxy; public metrics path is blocked by Caddy | Verify direct backend port is private, proxy path normalization, body/timeout limits, and error leakage |
| API -> auth/RBAC | Spoofing, elevation, repudiation | JWT expiry, role dependencies, ticket `can_view`, audit model | Test token algorithm/expiry, role boundaries, IDOR across tickets/comments/notifications, and audit completeness |
| API -> database | Tampering, information disclosure, denial of service | SQLAlchemy queries and Pydantic validation are used | Verify migrations, least-privileged DB user, injection resistance, transaction handling, backups, and row-level access behavior |
| API -> AI provider | Information disclosure, tampering, denial of service | PII masking, injection detection, fake provider default, self-service rate limit/timeout | Confirm masking coverage, provider logging/retention, prompt isolation, quotas, and secret handling |
| API/workers -> SNS/SQS | Tampering, repudiation, denial of service, elevation | Local DLQs and worker separation are documented | Verify IAM, queue policies, message authenticity, replay/idempotency, DLQ access, and endpoint privacy |
| Worker -> Operaton | Tampering, repudiation, elevation, denial of service | Dedicated workflow worker and internal Compose hostname | Verify REST authentication, network isolation, workflow authorization, and malicious task payload handling |
| Operations -> metrics/Grafana | Information disclosure, elevation, denial of service | Metrics blocked at public Caddy path; observability is an optional profile | Verify metrics labels do not contain secrets/PII, Grafana anonymous/admin settings, and network ACLs |
| CI/repository -> deployment | Tampering, information disclosure, elevation | IaC and CI are present in repository; secrets are expected in environment | Run secret/dependency/IaC scans only after approval; inspect branch protection and OIDC scope |

## Priority hypotheses for Phase 2

1. **Secret/configuration exposure:** prove that production overrides development JWT,
   database, Grafana, LocalStack, and cloud credential defaults.
2. **Authorization/IDOR:** exercise every ticket, comment, notification, AI, workflow, and
   audit route with employee, agent, and admin identities using only approved test data.
3. **Edge exposure:** verify that published Compose ports and management interfaces are
   private and that Caddy is the only public ingress.
4. **Browser hardening:** inspect deployed response headers and confirm CSP, HSTS,
   clickjacking, referrer, and MIME-sniffing protections.
5. **AI data boundaries:** verify prompt-injection handling, PII masking, retrieval role
   filters, provider retention, and rate/timeout behavior.
6. **Supply chain and CI:** run approved dependency, secret, container, IaC, and SAST tools
   after the user supplies permission and records the tool versions/results.

## Out of scope until explicitly authorized

- Production or third-party target testing.
- Credential guessing, destructive payloads, data exfiltration, persistence, or DoS.
- Installing scanners or downloading new dependencies.
- Fixing application code or changing deployment configuration.

## Evidence standard

Every later finding should include the affected component/endpoint, preconditions, exact
reproduction steps against the approved target, expected versus observed result, impact,
severity rationale, sanitized evidence, and a remediation recommendation. A static code
observation remains conditional until deployment evidence or a safe reproduction confirms it.
