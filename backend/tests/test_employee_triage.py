"""Only agents and admins triage a ticket (#213), on real Postgres.

Each test runs inside a transaction that is rolled back. Skipped if Postgres isn't reachable.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import Base, engine, get_db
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
            name=f"Test {role}", email=f"{role}-213@test.local", password_hash="x", role=role
        )
        for role in ("employee", "agent", "admin")
    }
    session.add_all(rows.values())
    session.flush()
    return rows


@pytest.fixture
def ticket(session: Session, people: dict[str, User]) -> Ticket:
    row = Ticket(
        number="INC-T213",
        type="incident",
        title="VPN",
        description="VPN fails",
        category="network",
        priority="medium",
        requester_id=people["employee"].id,
    )
    session.add(row)
    session.flush()
    return row


@pytest.fixture
def client(
    session: Session, people: dict[str, User], monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setattr("app.api.tickets.publish", lambda *args, **kwargs: None)
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[current_user] = lambda: people["employee"]
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_requester_can_edit_title_and_description(client: TestClient, ticket: Ticket) -> None:
    response = client.patch(
        f"/tickets/{ticket.id}", json={"title": "VPN still failing", "description": "Since 9am"}
    )

    assert response.status_code == 200
    assert response.json()["title"] == "VPN still failing"


@pytest.mark.parametrize("change", [{"priority": "critical"}, {"category": "security"}])
def test_requester_cannot_triage(
    client: TestClient, session: Session, ticket: Ticket, change: dict
) -> None:
    response = client.patch(f"/tickets/{ticket.id}", json=change)

    assert response.status_code == 403
    assert response.json()["detail"] == "Only agents can triage tickets"
    session.refresh(ticket)
    assert (ticket.category, ticket.priority) == ("network", "medium")


def test_triage_in_the_same_request_blocks_the_title_change(
    client: TestClient, session: Session, ticket: Ticket
) -> None:
    response = client.patch(f"/tickets/{ticket.id}", json={"title": "Urgent!", "priority": "high"})

    assert response.status_code == 403
    session.refresh(ticket)
    assert ticket.title == "VPN"


@pytest.mark.parametrize("role", ["agent", "admin"])
def test_staff_can_triage(
    client: TestClient, ticket: Ticket, people: dict[str, User], role: str
) -> None:
    app.dependency_overrides[current_user] = lambda: people[role]

    response = client.patch(
        f"/tickets/{ticket.id}", json={"priority": "critical", "category": "security"}
    )

    assert response.status_code == 200
    assert (response.json()["priority"], response.json()["category"]) == ("critical", "security")
