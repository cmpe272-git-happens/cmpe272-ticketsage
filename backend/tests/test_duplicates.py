"""Duplicate ticket detection (#70): embeddings, similarity search, privacy, endpoints.

Real Postgres + pgvector (each test rolls back), fake embedder: no model download, no LLM.
Skipped if Postgres isn't reachable.
"""

import itertools
import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.ai import duplicates
from app.ai.classify import build_ticket_text
from app.ai.duplicates import embed_ticket, find_similar, find_similar_to_ticket
from app.api.kb import get_embedder
from app.db import Base, engine, get_db
from app.kb.ingest import create_kb_tables
from app.main import app
from app.models.ai import TicketEmbedding
from app.models.core import SupportGroup, Ticket, User
from app.pii import mask_pii
from app.security import current_user
from tests.test_kb_ingest_search import FakeEmbedder

TABLES = [t.__table__ for t in (SupportGroup, User, Ticket, TicketEmbedding)]
NOW = datetime.now(UTC)
_numbers = itertools.count(1)
VPN = (
    "VPN not connecting after password change",
    "VPN authentication failed since my password change",
)


@pytest.fixture
def session() -> Iterator[Session]:
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("Postgres is not reachable")
    transaction = connection.begin()
    create_kb_tables(connection)  # makes sure the vector extension exists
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
    users = {
        name: User(name=name.title(), email=f"{name}-70@corp.example", password_hash="x", role=role)
        for name, role in (("ana", "employee"), ("ben", "employee"), ("sam", "agent"))
    }
    session.add_all(users.values())
    session.flush()
    return users


def masked(title: str, description: str):
    return mask_pii(build_ticket_text(title, description, "incident"))


def add_ticket(
    session, requester, title, description, *, status="new", created_at=NOW, embed=True
) -> Ticket:
    ticket = Ticket(
        number=f"INC-D{next(_numbers)}",
        type="incident",
        title=title,
        description=description,
        requester_id=requester.id,
        status=status,
        created_at=created_at,
    )
    session.add(ticket)
    session.flush()
    if embed:
        embed_ticket(session, ticket.id, masked(title, description), FakeEmbedder())
    return ticket


def search(session, viewer, title=VPN[0], description=VPN[1]):
    return find_similar(session, masked(title, description), FakeEmbedder(), viewer=viewer)


def test_same_problem_is_found(session, people) -> None:
    first = add_ticket(session, people["ana"], *VPN)

    found = search(session, people["sam"])

    assert [t.id for t in found] == [first.id]
    assert found[0].score >= duplicates.MIN_SIMILARITY


def test_unrelated_ticket_is_not_a_duplicate(session, people) -> None:
    add_ticket(session, people["ana"], "Printer jams on floor 2", "The kitchen printer jams")

    assert search(session, people["sam"]) == []


def test_closed_and_old_tickets_are_ignored(session, people) -> None:
    add_ticket(session, people["ana"], *VPN, status="resolved")
    add_ticket(session, people["ana"], *VPN, created_at=NOW - timedelta(days=45))

    assert search(session, people["sam"]) == []


def test_employees_only_see_their_own_tickets(session, people) -> None:
    mine = add_ticket(session, people["ana"], *VPN)
    add_ticket(session, people["ben"], *VPN)

    assert [t.id for t in search(session, people["ana"])] == [mine.id]
    assert len(search(session, people["sam"])) == 2  # agents see everyone's


def test_similar_to_a_ticket_excludes_itself(session, people) -> None:
    first = add_ticket(session, people["ana"], *VPN)
    second = add_ticket(session, people["ben"], *VPN)

    found = find_similar_to_ticket(session, second.id, viewer=people["sam"])

    assert [t.id for t in found] == [first.id]


def test_ticket_without_embedding_returns_none(session, people) -> None:
    ticket = add_ticket(session, people["ana"], *VPN, embed=False)

    assert find_similar_to_ticket(session, ticket.id, viewer=people["sam"]) is None


def test_embedding_again_replaces_it(session, people) -> None:
    ticket = add_ticket(session, people["ana"], *VPN)

    embed_ticket(session, ticket.id, masked("Printer jams", "Printer jams again"), FakeEmbedder())

    assert search(session, people["sam"]) == []


def test_threshold_file_is_well_formed() -> None:
    path = Path(__file__).resolve().parents[2] / "docs" / "eval" / "duplicate_pairs.json"
    pairs = json.loads(path.read_text())["pairs"]

    assert len(pairs) == 20
    assert sum(p["duplicate"] for p in pairs) == 10
    assert all(p["a"].strip() and p["b"].strip() for p in pairs)


# --- Endpoints ----------------------------------------------------------------------------


@pytest.fixture
def client(session: Session, people) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[get_embedder] = FakeEmbedder
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def sign_in(user: User) -> None:
    app.dependency_overrides[current_user] = lambda: user


def test_post_similar_while_typing(client, session, people) -> None:
    ticket = add_ticket(session, people["ana"], *VPN)
    sign_in(people["sam"])

    response = client.post("/tickets/similar", json={"title": VPN[0], "description": VPN[1]})

    assert response.status_code == 200
    [match] = response.json()
    assert match["number"] == ticket.number and match["score"] >= 0.6


def test_employee_can_not_see_others_tickets(client, session, people) -> None:
    other = add_ticket(session, people["ben"], *VPN)
    sign_in(people["ana"])

    assert (
        client.post("/tickets/similar", json={"title": VPN[0], "description": VPN[1]}).json() == []
    )
    assert client.get(f"/tickets/{other.id}/similar").status_code == 404


def test_get_similar_for_agents(client, session, people) -> None:
    first = add_ticket(session, people["ana"], *VPN)
    second = add_ticket(session, people["ben"], *VPN)
    sign_in(people["sam"])

    response = client.get(f"/tickets/{second.id}/similar")

    assert [t["id"] for t in response.json()] == [first.id]
    assert client.get("/tickets/999999/similar").status_code == 404


def test_title_is_required(client, people) -> None:
    sign_in(people["sam"])

    assert (
        client.post("/tickets/similar", json={"title": "", "description": "x"}).status_code == 422
    )
