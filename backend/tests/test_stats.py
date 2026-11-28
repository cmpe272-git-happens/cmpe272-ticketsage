"""GET /tickets/stats: the admin dashboard numbers, on real Postgres.

Each test runs inside a transaction that is rolled back. Skipped if Postgres isn't reachable.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import Base, engine, get_db
from app.main import app
from app.models.ai import (
    AIFeedbackRecord,
    AISuggestionRecord,
    SelfServiceEvent,
    TicketEmbedding,
)
from app.models.core import AuditLog, SLAPolicy, SupportGroup, Ticket, User
from app.security import current_user

TABLES = [
    t.__table__
    for t in (
        SupportGroup,
        User,
        SLAPolicy,
        Ticket,
        AuditLog,
        AISuggestionRecord,
        AIFeedbackRecord,
        TicketEmbedding,
        SelfServiceEvent,
    )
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
    # Start from no suggestions, whatever the local database holds.
    db.execute(delete(AISuggestionRecord))
    db.execute(delete(SelfServiceEvent))
    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def admin(session: Session) -> User:
    user = User(name="Admin", email="admin-185@test.local", password_hash="x", role="admin")
    session.add(user)
    session.flush()
    return user


@pytest.fixture
def client(session: Session, admin: User) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[current_user] = lambda: admin
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def add_suggestions(session: Session, admin: User, *rows: tuple[str, str | None]) -> None:
    """One ticket per (status, decision) pair, each with one AI suggestion."""
    for i, (status, decision) in enumerate(rows):
        ticket = Ticket(
            number=f"INC-S{i}",
            type="incident",
            title="t",
            description="d",
            requester_id=admin.id,
        )
        session.add(ticket)
        session.flush()
        session.add(
            AISuggestionRecord(
                ticket_id=ticket.id,
                status=status,
                status_reason="llm_error" if status == "failed" else None,
                decision=decision,
                decided_by=admin.id if decision else None,
            )
        )
    session.flush()


def test_acceptance_rate_counts_only_decided_suggestions(
    client: TestClient, session: Session, admin: User
) -> None:
    add_suggestions(
        session,
        admin,
        ("ready", "accepted"),
        ("ready", "accepted"),
        ("needs_review", "accepted"),
        ("ready", "overridden"),
        ("ready", None),  # not decided yet
        ("pending", None),
        ("failed", None),
    )

    body = client.get("/tickets/stats").json()

    assert body["ai_acceptance_rate"] == 0.75
    assert body["ai_decisions"] == 4


def test_no_decisions_is_zero(client: TestClient, session: Session, admin: User) -> None:
    add_suggestions(session, admin, ("ready", None), ("pending", None))

    body = client.get("/tickets/stats").json()

    assert body["ai_acceptance_rate"] == 0.0
    assert body["ai_decisions"] == 0


def test_deflection_rate_is_solved_over_shown(
    client: TestClient, session: Session, admin: User
) -> None:
    kinds = ["shown"] * 4 + ["solved"]
    session.add_all(SelfServiceEvent(user_id=admin.id, kind=k, doc_ids=["KB-0001"]) for k in kinds)
    session.flush()

    body = client.get("/tickets/stats").json()

    assert (body["self_service_shown"], body["self_service_solved"]) == (4, 1)
    assert body["deflection_rate"] == 0.25


def test_nothing_shown_is_zero_deflection(client: TestClient) -> None:
    body = client.get("/tickets/stats").json()

    assert (body["self_service_shown"], body["deflection_rate"]) == (0, 0.0)


def test_stats_are_admin_only(client: TestClient) -> None:
    app.dependency_overrides[current_user] = lambda: User(id=1, role="agent", name="a", email="a")

    assert client.get("/tickets/stats").status_code == 403
