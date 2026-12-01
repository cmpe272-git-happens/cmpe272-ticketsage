"""People's names in ticket and comment responses (#187), on real Postgres.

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
        "elena": User(
            name="Elena Rossi", email="elena-187@test.local", password_hash="x", role="employee"
        ),
        "jordan": User(
            name="Jordan Lee", email="jordan-187@test.local", password_hash="x", role="agent"
        ),
    }
    session.add_all(rows.values())
    session.flush()
    return rows


@pytest.fixture
def ticket(session: Session, people: dict[str, User]) -> Ticket:
    row = Ticket(
        number="INC-T187",
        type="incident",
        title="VPN",
        description="VPN fails",
        requester_id=people["elena"].id,
        assignee_id=people["jordan"].id,
    )
    session.add(row)
    session.flush()
    session.add(TicketComment(ticket_id=row.id, author_id=people["jordan"].id, body="On it"))
    session.flush()
    return row


@pytest.fixture
def client(session: Session, people: dict[str, User]) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[current_user] = lambda: people["jordan"]
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_ticket_has_requester_and_assignee_names(client: TestClient, ticket: Ticket) -> None:
    body = client.get(f"/tickets/{ticket.id}").json()

    assert (body["requester_name"], body["assignee_name"]) == ("Elena Rossi", "Jordan Lee")
    # The ids stay, so nothing that uses them breaks.
    assert body["requester_id"] == ticket.requester_id
    assert body["assignee_id"] == ticket.assignee_id


def test_unassigned_ticket_has_no_assignee_name(
    client: TestClient, session: Session, ticket: Ticket
) -> None:
    ticket.assignee_id = None
    session.flush()
    session.expire(ticket)

    assert client.get(f"/tickets/{ticket.id}").json()["assignee_name"] is None


def test_ticket_list_has_names(client: TestClient, ticket: Ticket) -> None:
    rows = [t for t in client.get("/tickets").json() if t["id"] == ticket.id]

    assert rows[0]["requester_name"] == "Elena Rossi"


def test_assigning_returns_the_new_assignee_name(
    client: TestClient, session: Session, ticket: Ticket, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.tickets.publish", lambda *args, **kwargs: None)
    agent = User(name="Sam Rivera", email="sam-187@test.local", password_hash="x", role="agent")
    session.add(agent)
    session.flush()

    body = client.patch(f"/tickets/{ticket.id}", json={"assignee_id": agent.id}).json()

    assert body["assignee_name"] == "Sam Rivera"


def test_comments_have_author_names(client: TestClient, ticket: Ticket) -> None:
    [comment] = client.get(f"/tickets/{ticket.id}/comments").json()

    assert (comment["author_name"], comment["body"]) == ("Jordan Lee", "On it")


def test_employee_sees_names_on_their_own_ticket(
    client: TestClient, ticket: Ticket, people: dict[str, User]
) -> None:
    app.dependency_overrides[current_user] = lambda: people["elena"]

    body = client.get(f"/tickets/{ticket.id}").json()

    assert body["assignee_name"] == "Jordan Lee"
