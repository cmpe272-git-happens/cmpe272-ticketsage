"""Who a ticket can be assigned to (#210), on real Postgres.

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
            name=f"Test {role}", email=f"{role}-210@test.local", password_hash="x", role=role
        )
        for role in ("employee", "agent", "admin")
    }
    rows["other_agent"] = User(
        name="Other agent", email="other-210@test.local", password_hash="x", role="agent"
    )
    session.add_all(rows.values())
    session.flush()
    return rows


@pytest.fixture
def ticket(session: Session, people: dict[str, User]) -> Ticket:
    row = Ticket(
        number="INC-T210",
        type="incident",
        title="VPN",
        description="VPN fails",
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
    app.dependency_overrides[current_user] = lambda: people["agent"]
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize("assignee", ["agent", "other_agent", "admin"])
def test_agent_can_assign_to_an_agent_or_admin(
    client: TestClient, ticket: Ticket, people: dict[str, User], assignee: str
) -> None:
    response = client.patch(f"/tickets/{ticket.id}", json={"assignee_id": people[assignee].id})

    assert response.status_code == 200
    assert response.json()["assignee_id"] == people[assignee].id


def test_cannot_assign_to_an_employee(
    client: TestClient, session: Session, ticket: Ticket, people: dict[str, User]
) -> None:
    response = client.patch(f"/tickets/{ticket.id}", json={"assignee_id": people["employee"].id})

    assert response.status_code == 422
    assert response.json()["detail"] == "Assignee must be a support agent or admin"
    session.refresh(ticket)
    assert ticket.assignee_id is None


def test_cannot_assign_to_a_missing_user(client: TestClient, ticket: Ticket) -> None:
    response = client.patch(f"/tickets/{ticket.id}", json={"assignee_id": 999_999})

    assert response.status_code == 422


def test_cannot_route_to_a_missing_group(client: TestClient, ticket: Ticket) -> None:
    response = client.patch(f"/tickets/{ticket.id}", json={"group_id": 999_999})

    assert response.status_code == 422
    assert response.json()["detail"] == "Support group not found"


def test_can_route_to_a_real_group(client: TestClient, session: Session, ticket: Ticket) -> None:
    group = SupportGroup(name="Test group 210")
    session.add(group)
    session.flush()

    response = client.patch(f"/tickets/{ticket.id}", json={"group_id": group.id})

    assert response.status_code == 200
    assert response.json()["group_id"] == group.id


def test_null_unassigns(
    client: TestClient, session: Session, ticket: Ticket, people: dict[str, User]
) -> None:
    ticket.assignee_id = people["agent"].id
    session.flush()

    response = client.patch(f"/tickets/{ticket.id}", json={"assignee_id": None})

    assert response.status_code == 200
    assert response.json()["assignee_id"] is None


def test_bad_assignee_changes_nothing_else(
    client: TestClient, session: Session, ticket: Ticket, people: dict[str, User]
) -> None:
    response = client.patch(
        f"/tickets/{ticket.id}",
        json={"status": "in_progress", "assignee_id": people["employee"].id},
    )

    assert response.status_code == 422
    session.refresh(ticket)
    assert ticket.status == "new"


def test_employee_still_cannot_assign(
    client: TestClient, ticket: Ticket, people: dict[str, User]
) -> None:
    app.dependency_overrides[current_user] = lambda: people["employee"]

    response = client.patch(f"/tickets/{ticket.id}", json={"assignee_id": people["agent"].id})

    assert response.status_code == 403
