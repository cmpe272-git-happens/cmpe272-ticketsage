# TicketSage Comprehensive Testing Report

**Author:** Navaneeth Puklath  
**Repository:** `cmpe272-git-happens/cmpe272-ticketsage`  
**Testing branch:** `testing`  
**Test date:** 2026-12-01  
**Scope:** Independent testing, test automation, security review, and test documentation

> **Update, Dec 2, 2026 (final `main` @ `e376fca`):** the backend suite that was blocked in the environment used for this report runs in CI against Postgres 16 + pgvector: [CI run #220](https://github.com/cmpe272-git-happens/cmpe272-ticketsage/actions/runs/46801363322) passed **508 backend tests (5 LocalStack tests skipped, 88% coverage)**, **88 frontend tests** and **5 Playwright tests**. On the AWS deployment, `JWT_SECRET` is a random value generated on the server (SEC-CONFIG-001), and Caddy returns 404 for `/api/metrics` (SEC-CONFIG-002).

## 1. Authorship and provenance

This report documents the testing work performed and committed by Navaneeth Puklath. It does not reattribute pre-existing application code or tests written by other team members.

The repository already contained backend and frontend test suites. Those suites are referenced as existing team coverage. New testing work attributed to this report includes:

- Comprehensive testing inventory and plan.
- Test case, findings, security, and summary documentation.
- `frontend/e2e/queue.e2e.ts`, covering Queue filtering, clearing filters, sorting, and `aria-sort` behavior.
- Execution of frontend unit, E2E, typecheck, lint, build, and backend Ruff checks.
- Source-level security review and documented conditional risks.

## 2. Features evaluated

The evaluation covered authentication, role-based navigation, employee tickets, agent queues, Queue filtering/sorting, ticket lifecycle, comments, SLA behavior, AI triage, knowledge-base/self-service, similar tickets, approvals, notifications, audit logging, admin dashboard, metrics, event workers, and deployment configuration.

(The separate feature inventory file was not merged to `main`; the areas evaluated are listed above.)

## 3. Commands executed

### Frontend

```bash
cd frontend
npm test
npm run typecheck
npm run lint
npm run build
npm run e2e
```

### Backend

```bash
cd backend
ruff check .
ruff format --check .
pytest -ra
```

Backend Python test tools were installed in an isolated temporary environment. The application dependencies were not fully available, so pytest collection was not counted as a passing backend run.

## 4. Results

| Area | Result | Evidence |
|---|---|---|
| Frontend unit tests | **PASS** — 14 files, 85 tests | `npm test` |
| Queue filter/sort E2E | **PASS** — added test | `frontend/e2e/queue.e2e.ts` |
| Full browser E2E | **PASS** — 5 tests | `npm run e2e` |
| TypeScript typecheck | **PASS** | `npm run typecheck` |
| Frontend lint | **PASS** | `npm run lint` |
| Production build | **PASS** | `npm run build` |
| Backend Ruff lint | **PASS** | `ruff check .` |
| Backend Ruff format | **PASS** — 121 files formatted | `ruff format --check .` |
| Backend pytest | **BLOCKED** — 39 collection errors | Missing FastAPI/SQLAlchemy/Pydantic/etc. in temporary environment |

The browser suite initially exposed an overly strict assertion in the new test: the filtered status correctly included `SLA breached` after `2 open`. The assertion was corrected to verify the required count with `toContainText`, and the complete suite then passed.

## 5. Detailed test cases and outcomes

| ID | Test case | Steps / sample input | Expected outcome | Actual outcome | Status |
|---|---|---|---|---|---|
| NAV-FE-001 | Frontend unit suite | Run `npm test` | All frontend tests execute | 14 files and 85 tests passed | PASS |
| NAV-FE-002 | Type safety | Run `npm run typecheck` | TypeScript reports no errors | Passed | PASS |
| NAV-FE-003 | Static lint | Run `npm run lint` | No lint violations | Passed | PASS |
| NAV-FE-004 | Production build | Run `npm run build` | Vite creates production assets | Build completed successfully | PASS |
| NAV-E2E-001 | Login/password visibility | Open login, show password, choose demo account, sign in | My tickets page appears | Passed | PASS |
| NAV-E2E-002 | Employee access control | Sign in as employee; navigate to `/queue` | Access-denied page appears | Passed | PASS |
| NAV-E2E-003 | Admin dashboard | Sign in as admin; open dashboard | Volume and SLA tiles appear | Passed | PASS |
| NAV-E2E-004 | Ticket lifecycle | Employee creates ticket; agent accepts AI triage, comments, resolves | Employee sees resolved ticket and notification | Passed | PASS |
| NAV-E2E-005 | Queue priority filter | Sign in as agent; choose `Priority=High` | Two matching tickets and filtered summary appear | Passed | PASS |
| NAV-E2E-006 | Clear Queue filters | Click `Clear filters` after filtering | Full open queue returns | Passed | PASS |
| NAV-E2E-007 | Queue priority sort | Click Priority header twice | Direction reverses and `aria-sort` changes | Passed | PASS |
| NAV-BE-001 | Backend lint | Run `ruff check .` | No Python lint errors | Passed | PASS |
| NAV-BE-002 | Backend format | Run `ruff format --check .` | All files already formatted | 121 files formatted | PASS |
| NAV-BE-003 | Backend pytest collection | Run `pytest -ra` | Test modules collect and execute | 39 collection errors from missing app dependencies | BLOCKED |
| NAV-SEC-001 | JWT default configuration review | Inspect `JWT_SECRET` default | Production must not use a public default | `change-me` default exists; deployment override not verified | REVIEW |
| NAV-SEC-002 | Metrics exposure review | Inspect `/metrics` route and Caddy path | Metrics should be internal-only | Caddy blocks public path; direct backend exposure not tested | REVIEW |
| NAV-SEC-003 | Security headers review | Inspect production Caddy config | Expected headers should be present or verified at runtime | Not visible in configuration; live response not tested | REVIEW |
| NAV-SEC-004 | Secret scan | Search repository for key/private-key/token patterns | No real secret committed | Placeholders and synthetic values only | PASS |

`REVIEW` means a source/configuration risk requiring deployment verification; it is not a confirmed exploit. `BLOCKED` means the test could not produce a valid application result.

## 6. Sample implementation code from `main`

The following short excerpts show the implementation behavior that the tests exercised. They are representative samples, not copied application source in full.

### 6.1 Backend JWT validation and RBAC

Source: [`backend/app/security.py`](../../backend/app/security.py)

```python
payload = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
user_id = int(payload["sub"])

def require_roles(*roles: str):
    def dependency(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return user

    return dependency
```

The security review checked that protected routes use the authenticated user dependency and role restrictions. Full runtime verification remains blocked by incomplete backend dependencies.

### 6.2 Ticket object access

Source: [`backend/app/api/tickets.py`](../../backend/app/api/tickets.py)

```python
def can_view(ticket: Ticket, user: User) -> bool:
    return user.role in {"agent", "admin"} or ticket.requester_id == user.id
```

This is the rule covered by the planned read-only IDOR/BOLA tests: employees should not retrieve another employee’s ticket by changing the numeric ID.

### 6.3 Queue priority sorting and accessible sort state

Source: [`frontend/src/pages/QueuePage.tsx`](../../frontend/src/pages/QueuePage.tsx)

```typescript
const PRIORITY_ORDER: Array<TicketPriority | null> = [
  'critical', 'high', 'medium', 'low', null,
]

function byPriority(a: Ticket, b: Ticket): number {
  return PRIORITY_ORDER.indexOf(a.priority) - PRIORITY_ORDER.indexOf(b.priority)
}
```

The table exposes the active direction to assistive technology:

```tsx
<th aria-sort={direction === 'asc' ? 'ascending' : 'descending'}>
  <button onClick={() => onSort(column)}>{children}</button>
</th>
```

### 6.4 New Queue browser test authored for this report

Source: [`frontend/e2e/queue.e2e.ts`](../../frontend/e2e/queue.e2e.ts)

```typescript
await page.getByLabel('Priority').selectOption('high')
await expect(page.getByRole('status')).toContainText('2 open')

const priorityHeader = page.getByRole('columnheader', { name: 'Priority' })
await priorityHeader.getByRole('button', { name: 'Priority' }).click()
await expect(priorityHeader).toHaveAttribute('aria-sort', 'ascending')
```

### 6.5 PII/secret masking contract

Source: [`backend/app/pii.py`](../../backend/app/pii.py)

```python
@dataclass(frozen=True)
class MaskedText:
    text: str
    counts: Mapping[str, int]
    _token: object = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self._token is not _CREATED_BY_MASKER:
            raise TypeError("MaskedText can only be created by app.pii.mask_pii()")
```

The intended control is that LLM-facing code receives `MaskedText`, not unprocessed ticket text. The backend masking tests are referenced but could not be collected in this environment.

## 7. Security review

### Confirmed vulnerabilities

No vulnerability was confirmed through an executed exploit or completed backend security suite.

### Conditional risks identified by source/configuration review

#### SEC-CONFIG-001 — Default JWT secret

`backend/app/config.py` and `.env.example` use `change-me` as the JWT secret default. If a production deployment fails to override it, an attacker could forge HS256 tokens. This is a **High** deployment risk if the default is active, but the deployed environment was not verified.

#### SEC-CONFIG-002 — Unauthenticated metrics endpoint

`GET /metrics` is unauthenticated in the backend. The production Caddy configuration blocks the public `/api/metrics` path, which reduces exposure. Direct backend exposure or an internal-network attacker could still read operational metrics.

#### SEC-CONFIG-003 — Security headers require deployment verification

The reviewed Caddy configuration does not visibly define CSP, HSTS, frame protection, or Referrer-Policy headers. These should be checked against the deployed HTTPS response.

### Security tests not fully executable

Backend authentication, RBAC, IDOR/BOLA, SQL injection, PII masking, prompt-injection, CORS, and runtime header tests require the complete backend dependency set and service environment. They are recorded as **BLOCKED**, not PASS.

## 8. Defects and blockers

No confirmed functional defect was found in the executed frontend, E2E, lint, typecheck, build, or Ruff checks.

The main blocker is backend dependency completeness: pytest starts, but all 39 backend test modules fail during collection because application dependencies are missing. This is a test-environment blocker, not proof of an application defect.

## 9. Referenced team coverage

The repository’s pre-existing tests are valuable coverage and were used to identify the application’s test surface. They remain attributed to their original commit authors. Relevant suites include:

- Backend API, ticket, workflow, SLA, AI, RAG, notification, migration, and observability tests under `backend/tests/`.
- Existing frontend page/component tests under `frontend/src/`.
- Existing login, role, dashboard, and lifecycle E2E tests under `frontend/e2e/`.

This report references that coverage without claiming authorship of those pre-existing tests.

## 10. Final assessment

The frontend and browser-tested workflows are in a demonstrable state: 85 frontend unit tests and 5 E2E tests passed, together with typecheck, lint, build, and Ruff checks.

The project should not receive a complete backend/security sign-off until the application dependencies are installed in Python 3.12 and pytest is rerun against the required PostgreSQL/LocalStack environment.

