"""Triage (response) SLA from creation, and the AI hint for the queue (#188), on real Postgres.

Each test runs inside a transaction that is rolled back. Skipped if Postgres isn't reachable.
"""

import itertools
import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import Base, engine, get_db
from app.events import EventType
from app.events.schemas import TicketEvent
from app.main import app
from app.models.ai import AIFeedbackRecord, AISuggestionRecord, TicketEmbedding
from app.models.core import (
    AuditLog,
    SLAPolicy,
    SupportGroup,
    Ticket,
    TicketComment,
    TicketStatusHistory,
    User,
)
from app.security import current_user
from app.services.sla import is_triaged
from app.workers.notifications import plan_notifications
from app.workers.sla_monitor import monitor_triage

TABLES = [
    t.__table__
    for t in (
        SupportGroup,
        User,
        SLAPolicy,
        Ticket,
        TicketComment,
        TicketStatusHistory,
        AuditLog,
        AISuggestionRecord,
        AIFeedbackRecord,
        TicketEmbedding,
    )
]
CREATED = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
RESPONSE = {"critical": 15, "high": 60, "medium": 240, "low": 480}
RESOLUTION = {"critical": 240, "high": 480, "medium": 1440, "low": 4320}


@pytest.fixture
def session() -> Iterator[Session]:
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("Postgres is not reachable")
    transaction = connection.begin()
    Base.metadata.create_all(connection, tables=TABLES)
    db = Session(bind=connection, join_transaction_mode="create_savepoint")
    for priority in RESPONSE:
        policy = db.scalar(select(SLAPolicy).where(SLAPolicy.priority == priority))
        if policy is None:
            db.add(SLAPolicy(priority=priority, response_minutes=0, resolution_minutes=0))
            db.flush()
            policy = db.scalar(select(SLAPolicy).where(SLAPolicy.priority == priority))
        policy.response_minutes = RESPONSE[priority]
        policy.resolution_minutes = RESOLUTION[priority]
    db.flush()
    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def groups(session: Session) -> dict[str, SupportGroup]:
    rows = {n: SupportGroup(name=f"{n} 188") for n in ("Identity", "Network")}
    session.add_all(rows.values())
    session.flush()
    return rows


@pytest.fixture
def people(session: Session, groups: dict[str, SupportGroup]) -> dict[str, User]:
    rows = {
        "elena": User(
            name="Elena", email="elena-188@test.local", password_hash="x", role="employee"
        ),
        "jordan": User(
            name="Jordan",
            email="jordan-188@test.local",
            password_hash="x",
            role="agent",
            group_id=groups["Identity"].id,
        ),
        "sam": User(
            name="Sam",
            email="sam-188@test.local",
            password_hash="x",
            role="agent",
            group_id=groups["Network"].id,
        ),
    }
    session.add_all(rows.values())
    session.flush()
    return rows


@pytest.fixture
def client(session: Session, people: dict[str, User], monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setattr("app.api.tickets.publish", lambda *args, **kwargs: None)
    monkeypatch.setattr("app.api.tickets.start_approval", lambda *args: "instance-1")
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[current_user] = lambda: people["jordan"]
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


_numbers = itertools.count(1)


def add_ticket(session: Session, people: dict[str, User], **values) -> Ticket:
    ticket = Ticket(
        number=values.pop("number", f"INC-T188-{next(_numbers)}"),
        type="incident",
        title="Entered my password on a fake payroll page",
        description="Phishing",
        requester_id=people["elena"].id,
        created_at=CREATED,
        **values,
    )
    session.add(ticket)
    session.flush()
    return ticket


def add_suggestion(session: Session, ticket: Ticket, group: SupportGroup, **values) -> None:
    session.add(
        AISuggestionRecord(
            ticket_id=ticket.id,
            status=values.get("status", "ready"),
            category="security",
            priority=values.get("priority", "critical"),
            support_group_id=group.id,
            confidence=0.9,
        )
    )
    session.flush()


# --- Triaged or not -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("values", "triaged"),
    [
        ({}, False),
        ({"category": "security", "priority": "critical"}, False),  # no group yet
        ({"category": "security", "priority": "critical", "group_id": 1}, True),
        ({"assignee_id": 1}, True),
        ({"status": "in_progress"}, True),
    ],
)
def test_is_triaged(values: dict, triaged: bool) -> None:
    ticket = Ticket(status=values.pop("status", "new"), **values)

    assert is_triaged(ticket) is triaged


# --- At creation --------------------------------------------------------------------------


def test_new_ticket_gets_a_triage_due_time_from_the_default_priority(
    client: TestClient, session: Session, people: dict[str, User]
) -> None:
    app.dependency_overrides[current_user] = lambda: people["elena"]
    before = datetime.now(UTC)

    body = client.post(
        "/tickets", json={"type": "incident", "title": "VPN down", "description": "VPN"}
    ).json()

    ticket = session.get(Ticket, body["id"])
    expected = timedelta(minutes=RESPONSE["medium"])
    assert before + expected - timedelta(seconds=5) <= ticket.triage_due_at
    assert ticket.triage_due_at <= datetime.now(UTC) + expected
    # The ticket itself still has no priority and no resolution SLA.
    assert (ticket.priority, ticket.sla_due_at) == (None, None)


# --- Save triage (PATCH) ------------------------------------------------------------------


def test_save_triage_counts_the_resolution_sla_from_creation(
    client: TestClient, session: Session, people: dict[str, User], groups
) -> None:
    ticket = add_ticket(session, people)

    client.patch(
        f"/tickets/{ticket.id}",
        json={"category": "security", "priority": "high", "group_id": groups["Identity"].id},
    )

    session.expire(ticket)
    assert ticket.sla_due_at == CREATED + timedelta(minutes=RESOLUTION["high"])
    assert is_triaged(ticket)


# --- The monitor --------------------------------------------------------------------------


def published(monkeypatch) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        "app.workers.sla_monitor.publish", lambda event, payload: events.append((event, payload))
    )
    return events


def test_untriaged_ticket_is_warned_then_breached_once(
    session: Session, people, groups, monkeypatch
) -> None:
    ticket = add_ticket(session, people, triage_due_at=CREATED + timedelta(minutes=15))
    add_suggestion(session, ticket, groups["Identity"])
    events = published(monkeypatch)

    assert monitor_triage(session, CREATED + timedelta(minutes=13)) == (1, 0)
    assert monitor_triage(session, CREATED + timedelta(minutes=14)) == (0, 0)  # once only
    assert monitor_triage(session, CREATED + timedelta(minutes=20)) == (0, 1)
    assert monitor_triage(session, CREATED + timedelta(minutes=30)) == (0, 0)

    assert [e for e, _ in events] == [EventType.SLA_WARNING, EventType.SLA_BREACHED]
    warning, breach = (payload["data"] for _, payload in events)
    assert warning["kind"] == "triage"
    assert warning["minutes_remaining"] == 2
    assert breach["minutes_overdue"] == 5
    # The agents of the group the AI suggested.
    assert breach["notify_user_ids"] == [people["jordan"].id]
    entry = session.scalar(select(AuditLog).where(AuditLog.action == "ticket.triage_breached"))
    assert (entry.entity_id, entry.actor_id) == (ticket.id, None)
    assert ticket.triage_breached is True


def test_triage_or_assignment_stops_the_clock(session: Session, people, monkeypatch) -> None:
    due = CREATED + timedelta(minutes=15)
    assigned = add_ticket(
        session, people, number="INC-T188A", triage_due_at=due, assignee_id=people["sam"].id
    )
    triaged = add_ticket(
        session,
        people,
        number="INC-T188B",
        triage_due_at=due,
        category="security",
        priority="high",
        group_id=people["sam"].group_id,
    )
    events = published(monkeypatch)

    assert monitor_triage(session, CREATED + timedelta(hours=1)) == (0, 0)
    assert events == []
    assert not assigned.triage_breached and not triaged.triage_breached


def test_without_an_ai_group_every_agent_is_told(session: Session, people, monkeypatch) -> None:
    add_ticket(session, people, number="INC-T188C", triage_due_at=CREATED + timedelta(minutes=15))
    events = published(monkeypatch)

    monitor_triage(session, CREATED + timedelta(hours=1))

    [(_, payload)] = events
    assert set(payload["data"]["notify_user_ids"]) >= {people["jordan"].id, people["sam"].id}
    assert people["elena"].id not in payload["data"]["notify_user_ids"]


def test_triage_events_notify_the_chosen_agents() -> None:
    event = TicketEvent.model_validate(
        {
            "event_type": "SLABreached",
            "ticket_id": 7,
            "data": {"kind": "triage", "minutes_overdue": 5, "notify_user_ids": [3, 4]},
        }
    )

    planned = plan_notifications(event, None)

    assert [(p.user_id, p.message) for p in planned] == [
        (3, "Triage overdue: ticket #7 is waiting for triage by 5 minutes."),
        (4, "Triage overdue: ticket #7 is waiting for triage by 5 minutes."),
    ]


# --- Queue hints --------------------------------------------------------------------------


def test_hints_show_the_ai_suggestion_for_untriaged_tickets_most_urgent_first(
    client: TestClient, session: Session, people, groups
) -> None:
    later = add_ticket(
        session, people, number="INC-T188D", triage_due_at=CREATED + timedelta(hours=4)
    )
    urgent = add_ticket(
        session, people, number="INC-T188E", triage_due_at=CREATED + timedelta(minutes=15)
    )
    add_suggestion(session, urgent, groups["Identity"])
    add_ticket(  # assigned: not in the hints
        session, people, number="INC-T188F", assignee_id=people["sam"].id
    )

    hints = client.get("/tickets/triage-hints").json()

    ids = [h["ticket_id"] for h in hints]
    assert ids.index(urgent.id) < ids.index(later.id)
    first = next(h for h in hints if h["ticket_id"] == urgent.id)
    assert (first["ai_priority"], first["ai_category"]) == ("critical", "security")
    assert first["ai_support_group_id"] == groups["Identity"].id
    pending = next(h for h in hints if h["ticket_id"] == later.id)
    assert pending["ai_priority"] is None
    # The ticket itself is unchanged: the AI only suggests.
    session.expire(urgent)
    assert (urgent.priority, urgent.category, urgent.group_id) == (None, None, None)


def test_employees_cannot_see_the_hints(client: TestClient, people) -> None:
    app.dependency_overrides[current_user] = lambda: people["elena"]

    assert client.get("/tickets/triage-hints").status_code == 403


def test_hints_do_not_leak_into_ticket_responses(client: TestClient, session, people) -> None:
    ticket = add_ticket(
        session, people, number="INC-T188G", triage_due_at=CREATED + timedelta(minutes=15)
    )
    app.dependency_overrides[current_user] = lambda: people["elena"]

    body = client.get(f"/tickets/{ticket.id}").json()

    assert not {"triage_due_at", "ai_priority"} & set(body)
    assert json.dumps(body).find("critical") == -1
