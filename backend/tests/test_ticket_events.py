"""Which events PATCH /tickets/{id} publishes (#199), on real Postgres.

Each test runs inside a transaction that is rolled back. Skipped if Postgres isn't reachable.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import Base, engine, get_db
from app.events import EventType
from app.main import app
from app.models.core import AuditLog, SLAPolicy, SupportGroup, Ticket, TicketStatusHistory, User
from app.security import current_user

TABLES = [
    t.__table__ for t in (SupportGroup, User, SLAPolicy, Ticket, TicketStatusHistory, AuditLog)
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
def group(session: Session) -> SupportGroup:
    row = SupportGroup(name="Network Ops T199")
    session.add(row)
    session.flush()
    return row


@pytest.fixture
def people(session: Session, group: SupportGroup) -> dict[str, User]:
    rows = {
        "priya": User(
            name="Priya Patel", email="priya-199@test.local", password_hash="x", role="employee"
        ),
        "sam": User(
            name="Sam Rivera",
            email="sam-199@test.local",
            password_hash="x",
            role="agent",
            group_id=group.id,
        ),
    }
    session.add_all(rows.values())
    session.flush()
    return rows


@pytest.fixture
def ticket(session: Session, people: dict[str, User], group: SupportGroup) -> Ticket:
    """A new ticket already routed to a group, as after accepting the AI's suggestion."""
    row = Ticket(
        number="INC-T199",
        type="incident",
        title="VPN",
        description="VPN fails after a password change",
        requester_id=people["priya"].id,
        group_id=group.id,
    )
    session.add(row)
    session.flush()
    return row


@pytest.fixture
def sent(people: dict[str, User], session: Session, monkeypatch) -> Iterator[list]:
    events: list[tuple[str, dict]] = []
    monkeypatch.setattr(
        "app.api.tickets.emit",
        lambda event_type, ticket, actor_id, data=None: events.append((str(event_type), data)),
    )
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[current_user] = lambda: people["sam"]
    try:
        yield events
    finally:
        app.dependency_overrides.clear()


def test_assign_to_me_sends_one_assignment_with_the_group_name(
    ticket: Ticket, people: dict[str, User], sent: list
) -> None:
    sam = people["sam"]

    response = TestClient(app).patch(
        f"/tickets/{ticket.id}", json={"assignee_id": sam.id, "status": "assigned"}
    )

    assert response.status_code == 200
    assert sent == [
        (
            EventType.TICKET_ASSIGNED,
            {
                "assignee_id": sam.id,
                "group_id": ticket.group_id,
                "support_group": "Network Ops T199",
                "previous_assignee_id": None,
            },
        ),
        (EventType.TICKET_STATUS_CHANGED, {"from_status": "new", "to_status": "assigned"}),
    ]


def test_status_changes_on_a_routed_ticket_send_no_assignment(
    session: Session, ticket: Ticket, people: dict[str, User], sent: list
) -> None:
    ticket.assignee_id = people["sam"].id
    ticket.status = "assigned"
    session.flush()
    client = TestClient(app)

    assert client.patch(f"/tickets/{ticket.id}", json={"status": "in_progress"}).status_code == 200
    assert client.patch(f"/tickets/{ticket.id}", json={"status": "resolved"}).status_code == 200

    assert sent == [
        (EventType.TICKET_STATUS_CHANGED, {"from_status": "assigned", "to_status": "in_progress"}),
        (EventType.TICKET_RESOLVED, {"from_status": "in_progress", "to_status": "resolved"}),
    ]
