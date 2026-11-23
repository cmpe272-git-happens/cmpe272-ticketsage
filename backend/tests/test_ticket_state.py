from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.tickets import ALLOWED_TRANSITIONS, can_change_status, change_status
from app.taxonomy import TicketStatus


class FakeSession:
    def __init__(self):
        self.items = []

    def add(self, item):
        self.items.append(item)


def test_lifecycle_rules_cover_the_planned_states():
    assert TicketStatus.ASSIGNED in ALLOWED_TRANSITIONS[TicketStatus.NEW]
    assert TicketStatus.RESOLVED in ALLOWED_TRANSITIONS[TicketStatus.IN_PROGRESS]
    assert ALLOWED_TRANSITIONS[TicketStatus.CLOSED] == set()


def test_valid_status_change_records_history_and_timestamps():
    db = FakeSession()
    ticket = SimpleNamespace(id=7, status="in_progress", resolved_at=None, closed_at=None)

    change_status(db, ticket, TicketStatus.RESOLVED, actor_id=2)

    assert ticket.status == TicketStatus.RESOLVED
    assert ticket.resolved_at is not None
    assert any(item.__class__.__name__ == "TicketStatusHistory" for item in db.items)


def test_invalid_status_change_is_rejected():
    with pytest.raises(HTTPException, match="Cannot transition"):
        change_status(
            FakeSession(), SimpleNamespace(id=7, status="closed"), TicketStatus.NEW, actor_id=2
        )


def test_employees_cannot_change_ticket_status():
    assert can_change_status("employee") is False
    assert can_change_status("agent") is True
    assert can_change_status("admin") is True
