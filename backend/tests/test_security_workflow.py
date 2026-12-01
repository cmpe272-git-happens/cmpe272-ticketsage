from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.api.schemas import ApprovalRequest, CommentCreate, TicketCreate
from app.workers.camunda import escalate_overdue_approvals


class FakeDb:
    def __init__(self, tickets):
        self.tickets = tickets
        self.audit_entries = []

    def scalars(self, _query):
        return self.tickets

    def add(self, entry):
        self.audit_entries.append(entry)

    def commit(self):
        pass


def test_input_limits_reject_oversized_ticket_and_comment():
    with pytest.raises(ValidationError):
        TicketCreate(type="incident", title="VPN", description="x" * 10001)
    with pytest.raises(ValidationError):
        CommentCreate(body="x" * 5001)


def test_approval_input_rejects_invalid_decision():
    with pytest.raises(ValidationError):
        ApprovalRequest(decision="approve-now", note="x")


def test_unattended_approval_is_escalated_after_24_hours():
    started = datetime(2026, 11, 20, 10, tzinfo=UTC)
    ticket = SimpleNamespace(
        id=9, workflow_status="awaiting_approval", status="new", workflow_started_at=started
    )
    db = FakeDb([ticket])

    assert escalate_overdue_approvals(db, started + timedelta(hours=24)) == 1
    assert ticket.workflow_status == "escalated"
    assert ticket.status == "escalated"
    assert db.audit_entries[0].action == "workflow.escalated"
