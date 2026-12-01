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

No confirmed exploitable vulnerability was established by the executed checks. The primary security limitation is incomplete backend and browser execution in this environment.

