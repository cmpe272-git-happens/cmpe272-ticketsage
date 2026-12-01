# TicketSage Security Test Report

Test date: 2026-12-01

## Scope and method

This report covers the implemented authentication, RBAC, object access, input validation, AI guardrails, PII masking, API error handling, secrets scan, and security-header review. Testing was non-destructive. Backend security tests could not execute because pytest is unavailable; therefore they are BLOCKED rather than PASS.

## Results

| Security Test ID | OWASP category | Component/API | Test performed | Expected secure behavior | Actual result | Status | Severity | Evidence |
|---|---|---|---|---|---|---|---|---|
| SEC-AUTH-001 | A07 Identification and Authentication | `/auth/login`, `/auth/me` | Invalid/missing credentials | Reject without session/data | Not executed locally | BLOCKED | High | Backend tooling unavailable |
| SEC-RBAC-001 | A01 Broken Access Control | `/audit`, `/tickets/stats`, ticket actions | Employee/agent direct API access | 403 for disallowed role | Assertions exist; not executed locally | BLOCKED | High | Existing API tests |
| SEC-IDOR-001 | A01 Broken Access Control | Ticket/comment IDs | Read-only foreign/nonexistent IDs | No unauthorized disclosure | Not independently executed | BLOCKED | High | Requires backend fixtures |
| SEC-XSS-001 | A03 Injection | Ticket/comment text | Harmless script payload | Escaped/rejected | Not independently executed | BLOCKED | Medium | Requires browser/API execution |
| SEC-SQLI-001 | A03 Injection | Search/query fields | Harmless SQL metacharacters | Parameterized/validated query | Not independently executed | BLOCKED | High | Requires backend execution |
| SEC-PII-001 | A09 Logging and Monitoring Failures | AI/logging pipeline | Synthetic emails, tokens, passwords | Mask before logs/LLM | Existing tests cover masking; suite blocked | BLOCKED | High | `test_pii.py`, `test_rag.py` |
| SEC-INJ-001 | LLM prompt injection | AI classifier/RAG | Injection corpus and false-positive set | Flag attacks; avoid sending flagged input | Existing tests cover behavior; suite blocked | BLOCKED | High | `test_injection.py`, `docs/eval/injection_tickets.json` |
| SEC-SECRET-001 | A05 Security Misconfiguration | Repository | Pattern scan for keys/private keys | No real secret committed | Only placeholders and synthetic test values found | PASS* | Medium | `.env.example`, test fixtures |
| SEC-HEADER-001 | A05 Security Misconfiguration | HTTP responses | Review CSP, HSTS, frame, MIME, referrer headers | Appropriate headers in deployed configuration | Not validated against a running server | BLOCKED | Medium | Requires deployed endpoint |
| SEC-DEP-001 | A06 Vulnerable Components | npm/Python dependencies | Existing audit tooling | Findings documented, no auto-upgrades | Not executed for Python; npm install reported 0 vulnerabilities | BLOCKED | Medium | `npm ci` audit output |

`PASS*` means the repository scan found no real credential; it does not certify runtime or third-party security.

## Findings

### SEC-CONFIG-001 — Insecure default JWT signing secret

**Severity:** High if the default reaches a deployed environment; otherwise a configuration risk.

**Evidence:** `backend/app/config.py` and `.env.example` use `JWT_SECRET=change-me` as the default/example value.

**Impact:** If production starts without overriding `JWT_SECRET`, an attacker who knows the public default could forge HS256 tokens and impersonate users. This was not confirmed against the deployed environment.

**Recommended remediation:** Require a strong deployment-provided secret in production and fail startup when the default value is used. Do not print or commit the replacement secret.

### SEC-CONFIG-002 — Backend metrics endpoint is unauthenticated when directly reachable

**Severity:** Medium, dependent on network exposure.

**Evidence:** `backend/app/api/metrics.py` exposes `GET /metrics` without authentication. The production Caddy configuration blocks `/api/metrics`, which reduces public exposure, but direct backend or internal-network access may still expose operational metrics.

**Impact:** Request routes/status counts and AI/worker operational metrics could aid reconnaissance or reveal sensitive operational information if the backend port is exposed.

**Recommended remediation:** Keep the endpoint reachable only from the Prometheus network or protect it with network policy/authentication. Confirm the deployed security group does not expose the backend port publicly.

### SEC-CONFIG-003 — Security headers were not observed in configuration review

**Severity:** Low/Medium, dependent on deployment.

**Evidence:** The reviewed Caddy configuration enables HTTPS/encoding but does not visibly set CSP, HSTS, frame protection, or Referrer-Policy headers.

**Impact:** Browser defense-in-depth is reduced if these headers are not supplied elsewhere.

**Recommended remediation:** Verify response headers on the deployed HTTPS endpoint and add an appropriate security-header policy if absent.

No exploit was executed for these configuration risks. The primary limitation remains incomplete backend runtime testing.

