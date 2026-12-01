"""Internal notes stay with staff (#211, #212), on real Postgres.

Each test runs inside a transaction that is rolled back. Skipped if Postgres isn't reachable.
"""

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import Base, engine, get_db
from app.events import EventType, TicketEvent
from app.main import app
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
from app.workers.notifications import TicketParticipants, plan_notifications

TABLES = [
    t.__table__
    for t in (SupportGroup, User, SLAPolicy, Ticket, TicketComment, TicketStatusHistory, AuditLog)
]


@pytest.fixture
def session() -> Iterator[Session]:
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("Postgres is not reachable")
    transaction = connection.begin()
    Base.metadata.create_all(connection, tables=TABLES)
    db = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def people(session: Session) -> dict[str, User]:
    rows = {
        role: User(
            name=f"Test {role}", email=f"{role}-211@test.local", password_hash="x", role=role
        )
        for role in ("employee", "agent", "admin")
    }
    session.add_all(rows.values())
    session.flush()
    return rows


@pytest.fixture
def ticket(session: Session, people: dict[str, User]) -> Ticket:
    row = Ticket(
        number="INC-T211",
        type="incident",
        title="VPN",
        description="VPN fails",
        requester_id=people["employee"].id,
        assignee_id=people["agent"].id,
    )
    session.add(row)
    session.flush()
    session.add_all(
        [
            TicketComment(ticket_id=row.id, author_id=people["agent"].id, body="Public reply"),
            TicketComment(
                ticket_id=row.id,
                author_id=people["agent"].id,
                body="Internal: user may be phished",
                is_internal=True,
            ),
        ]
    )
    session.flush()
    return row


@pytest.fixture
def published(monkeypatch: pytest.MonkeyPatch) -> list[tuple[EventType, dict]]:
    events: list[tuple[EventType, dict]] = []
    monkeypatch.setattr(
        "app.api.tickets.publish", lambda event_type, payload: events.append((event_type, payload))
    )
    return events


@pytest.fixture
def client(session: Session, people: dict[str, User]) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[current_user] = lambda: people["agent"]
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def bodies(response) -> list[str]:
    return [c["body"] for c in response.json()]


# --- #211: who can read and write internal notes


@pytest.mark.parametrize("role", ["agent", "admin"])
def test_staff_see_internal_notes(
    client: TestClient, ticket: Ticket, people: dict[str, User], role: str
) -> None:
    app.dependency_overrides[current_user] = lambda: people[role]

    assert bodies(client.get(f"/tickets/{ticket.id}/comments")) == [
        "Public reply",
        "Internal: user may be phished",
    ]


def test_employee_never_gets_internal_notes(
    client: TestClient, ticket: Ticket, people: dict[str, User]
) -> None:
    app.dependency_overrides[current_user] = lambda: people["employee"]

    assert bodies(client.get(f"/tickets/{ticket.id}/comments")) == ["Public reply"]


def test_employee_cannot_post_an_internal_note(
    client: TestClient, session: Session, ticket: Ticket, people: dict[str, User], published
) -> None:
    app.dependency_overrides[current_user] = lambda: people["employee"]

    response = client.post(
        f"/tickets/{ticket.id}/comments", json={"body": "Still broken", "is_internal": True}
    )

    assert response.status_code == 201
    assert response.json()["is_internal"] is False
    assert "Still broken" in bodies(client.get(f"/tickets/{ticket.id}/comments"))


def test_agent_can_post_an_internal_note(client: TestClient, ticket: Ticket, published) -> None:
    response = client.post(
        f"/tickets/{ticket.id}/comments", json={"body": "Checking logs", "is_internal": True}
    )

    assert response.status_code == 201
    assert response.json()["is_internal"] is True


# --- #212: the event says whether the note is internal, so the requester isn't told


@pytest.mark.parametrize("internal", [True, False])
def test_comment_event_has_author_and_internal_flag(
    client: TestClient, ticket: Ticket, people: dict[str, User], published, internal: bool
) -> None:
    comment_id = client.post(
        f"/tickets/{ticket.id}/comments", json={"body": "Note", "is_internal": internal}
    ).json()["id"]

    [(event_type, payload)] = published
    assert event_type == EventType.COMMENT_ADDED
    assert payload["data"] == {
        "comment_id": comment_id,
        "author_id": people["agent"].id,
        "internal": internal,
    }


def test_internal_note_from_the_api_does_not_notify_the_requester(
    client: TestClient, session: Session, ticket: Ticket, people: dict[str, User], published
) -> None:
    """End to end: the API's event, then the notification worker's rules."""
    admin = people["admin"]
    app.dependency_overrides[current_user] = lambda: admin
    client.post(f"/tickets/{ticket.id}/comments", json={"body": "Note", "is_internal": True})

    [(event_type, payload)] = published
    event = TicketEvent(
        event_type=event_type,
        ticket_id=ticket.id,
        actor_id=payload["actor_id"],
        data=payload["data"],
    )
    participants = TicketParticipants(
        requester_id=people["employee"].id, assignee_id=people["agent"].id, number="INC-T211"
    )
    recipients = [n.user_id for n in plan_notifications(event, participants)]

    assert recipients == [people["agent"].id]


def test_audit_entry_has_the_comment_id(
    client: TestClient, session: Session, ticket: Ticket, published
) -> None:
    comment_id = client.post(f"/tickets/{ticket.id}/comments", json={"body": "Hi"}).json()["id"]

    entry = session.scalar(
        select(AuditLog).where(
            AuditLog.action == "ticket.comment_added", AuditLog.entity_id == ticket.id
        )
    )
    assert json.loads(entry.details) == {"comment_id": comment_id}
