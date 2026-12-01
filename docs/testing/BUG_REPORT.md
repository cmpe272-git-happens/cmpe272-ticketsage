# TicketSage Bug Report

## Confirmed application defects

No application defect was confirmed during the tests that executed successfully. Frontend unit/build checks passed.

## Testing blockers

### BLOCKER-001 — Backend application dependencies are incomplete

**Severity:** Medium (testing completeness)

**Component:** Local test environment

**Description:** Pytest and Ruff are installed in an isolated environment, but backend application dependencies are incomplete.

**Reproduction:** From `backend/`, run `pytest -ra`.

**Expected:** Backend tests and static checks execute.

**Actual:** Pytest starts but all 39 test modules fail collection with missing modules such as `fastapi`, `sqlalchemy`, `pydantic`, `boto3`, and `alembic`. Ruff passes.

**Recommended action:** Complete installation of `backend/requirements-dev.txt` in a supported Python 3.12 environment and rerun. No production fix was made.


