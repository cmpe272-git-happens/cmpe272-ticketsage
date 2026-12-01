# TicketSage Test Plan

## Scope

This plan evaluates the implemented TicketSage backend, frontend, worker integrations, workflow, knowledge base, AI guardrails, and operational endpoints. It uses the repository's existing pytest, Vitest, and Playwright architecture. Production code is out of scope for modification.

## Test levels

| Level | Objective | Tool | Evidence |
|---|---|---|---|
| Unit/API | Validate service rules, schemas, authorization, response codes, and data transformations | pytest | `backend/tests/` |
| Frontend unit | Validate rendered workflows, role behavior, form validation, and mocked API interactions | Vitest + Testing Library | `frontend/src/**/*.test.*` |
| E2E | Validate browser workflows and navigation | Playwright | `frontend/e2e/` |
| Integration | Validate database, migrations, LocalStack, workers, and workflow boundaries | pytest + configured services | backend integration tests and Compose |
| Security | Validate authentication, RBAC, object access, injection filtering, masking, and disclosure controls | pytest, frontend tests, manual non-destructive checks | security report |

## Functional coverage

Positive, negative, boundary, duplicate, invalid-state, role, and error-path cases are required for login, ticket CRUD, comments, queue operations, SLA states, AI suggestion lifecycle, KB search, self-service, approvals, notifications, audit, stats, and workflow status. Existing tests are the primary test cases; new tests should be added only where an implemented behavior has no reliable coverage.

## API coverage

For each implemented route, test the valid method and response shape, malformed or missing fields, unauthenticated access, role restrictions, nonexistent IDs, duplicate operations, and invalid state transitions. Confirm that error responses do not disclose secrets or stack traces.

## Frontend coverage

Cover login/logout, protected navigation, ticket creation/detail/update, queue views/search/filter/sort, dashboard, audit, notifications, AI actions, self-service, similar tickets, approvals, validation messages, and role-specific menus. Prefer accessible queries and isolated mocked server state.

## Security coverage

Non-destructive checks cover invalid credentials, missing/invalid authorization, horizontal and vertical RBAC, BOLA/IDOR using read-only requests, harmless SQLi/XSS strings, input length/types, prompt-injection filtering, PII/secret masking, security headers, CORS, committed-secret patterns, and dependency audit output. Findings are not inferred from unexecuted tests.

## Exit criteria

All executed tests must be recorded with command, date, result, and evidence. Infrastructure or dependency limitations are BLOCKED, not PASS. A release recommendation requires the limitations and unresolved defects to be visible in `TEST_SUMMARY.md`.

