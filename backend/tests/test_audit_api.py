"""Audit log for admins (GET /audit, GET /audit/actors), on real Postgres.

Each test runs inside a transaction that is rolled back. Skipped if Postgres isn't reachable.
"""

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import Base, engine, get_db
from app.main import app
from app.models.core import AuditLog, SupportGroup, Ticket, User
from app.security import current_user

TABLES = [t.__table__ for t in (SupportGroup, User, Ticket, AuditLog)]
START = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)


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
    names = {"employee": "Priya Test", "agent": "Sam Test", "admin": "Morgan Test"}
    users = {
        role: User(name=name, email=f"{role}-71@test.local", password_hash="x", role=role)
        for role, name in names.items()
    }
    session.add_all(users.values())
    session.flush()
    return users


@pytest.fixture
def tickets(session: Session, people: dict[str, User]) -> dict[str, Ticket]:
    rows = {
        number: Ticket(
            number=number,
            type="incident",
            title=number,
            description=number,
            requester_id=people["employee"].id,
            created_at=START,
        )
        for number in ("INC-T71A", "INC-T71B")
    }
    session.add_all(rows.values())
    session.flush()
    return rows


@pytest.fixture
def entries(session: Session, people: dict[str, User], tickets: dict[str, Ticket]) -> None:
    a, b = tickets["INC-T71A"].id, tickets["INC-T71B"].id
    employee, agent = people["employee"].id, people["agent"].id
    log = [
        (employee, "ticket.created", a, {"number": "INC-T71A"}),
        (None, "ai_suggestion.created", a, {"suggestion_id": 1, "model": "fake-llm"}),
        (agent, "ai_suggestion.accepted", a, {"suggestion_id": 1}),
        (agent, "ticket.status_changed", a, {"from": "new", "to": "assigned"}),
        (employee, "ticket.created", b, {"number": "INC-T71B"}),
    ]
    session.add_all(
        AuditLog(
            actor_id=actor,
            action=action,
            entity_type="ticket",
            entity_id=entity,
            details=json.dumps(details),
            created_at=START + timedelta(minutes=i),
        )
        for i, (actor, action, entity, details) in enumerate(log)
    )
    session.flush()


@pytest.fixture
def client(session: Session, people: dict[str, User]) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[current_user] = lambda: people["admin"]
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def actions(response) -> list[str]:
    return [(item["ticket_number"], item["action"]) for item in response.json()["items"]]


def test_lists_newest_first_with_names_and_details(client: TestClient, entries: None) -> None:
    response = client.get("/audit")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 5
    assert actions(response) == [
        ("INC-T71B", "ticket.created"),
        ("INC-T71A", "ticket.status_changed"),
        ("INC-T71A", "ai_suggestion.accepted"),
        ("INC-T71A", "ai_suggestion.created"),
        ("INC-T71A", "ticket.created"),
    ]
    changed, _, ai = body["items"][1], body["items"][2], body["items"][3]
    assert (changed["actor_name"], changed["actor_role"]) == ("Sam Test", "agent")
    assert changed["details"] == {"from": "new", "to": "assigned"}
    assert (ai["actor_id"], ai["actor_name"]) == (None, None)


def test_filters_by_ticket_number_ignoring_case(client: TestClient, entries: None) -> None:
    response = client.get("/audit", params={"ticket_number": " inc-t71b "})

    assert response.json()["total"] == 1
    assert actions(response) == [("INC-T71B", "ticket.created")]


def test_filters_ai_and_system_or_people(
    client: TestClient, entries: None, people: dict[str, User]
) -> None:
    system = client.get("/audit", params={"actor_type": "system"})
    human = client.get("/audit", params={"actor_type": "human"})
    agent = client.get("/audit", params={"actor_id": people["agent"].id})

    assert actions(system) == [("INC-T71A", "ai_suggestion.created")]
    assert human.json()["total"] == 4
    assert actions(agent) == [
        ("INC-T71A", "ticket.status_changed"),
        ("INC-T71A", "ai_suggestion.accepted"),
    ]


def test_pages_with_limit_and_offset(client: TestClient, entries: None) -> None:
    response = client.get("/audit", params={"limit": 2, "offset": 2})

    assert response.json()["total"] == 5
    assert actions(response) == [
        ("INC-T71A", "ai_suggestion.accepted"),
        ("INC-T71A", "ai_suggestion.created"),
    ]
    assert client.get("/audit", params={"limit": 201}).status_code == 422


def test_actors_are_the_people_in_the_log(client: TestClient, entries: None) -> None:
    response = client.get("/audit/actors")

    assert response.status_code == 200
    # The admin made no changes, so only the employee and the agent are listed (by name).
    assert [user["name"] for user in response.json()] == ["Priya Test", "Sam Test"]


@pytest.mark.parametrize("role", ["employee", "agent"])
def test_only_admins_can_read_the_audit_log(
    client: TestClient, entries: None, people: dict[str, User], role: str
) -> None:
    app.dependency_overrides[current_user] = lambda: people[role]

    assert client.get("/audit").status_code == 403
    assert client.get("/audit/actors").status_code == 403
