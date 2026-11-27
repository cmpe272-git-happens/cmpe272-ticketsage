"""Thumbs up / down on AI suggestions (POST /tickets/{id}/ai-suggestion/feedback, #73).

Real Postgres (each test rolls back), no LLM. Skipped if Postgres isn't reachable.
"""

import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.ai.feedback import FeedbackError, give_feedback
from app.ai.schemas import AISuggestion, FeedbackRating
from app.ai.suggestions import save_suggestion
from app.db import Base, engine, get_db
from app.main import app
from app.models.ai import AIFeedbackRecord, AISuggestionRecord
from app.models.core import AuditLog, SupportGroup, Ticket, User
from app.security import current_user
from tests.test_ai_suggestions import answered, classified

TABLES = [
    t.__table__
    for t in (SupportGroup, User, Ticket, AuditLog, AISuggestionRecord, AIFeedbackRecord)
]
UP, DOWN = FeedbackRating.UP, FeedbackRating.DOWN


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
def agents(session: Session) -> list[User]:
    users = [
        User(name=f"Agent {i}", email=f"agent{i}-73@test.local", password_hash="x", role="agent")
        for i in (1, 2)
    ]
    session.add_all(users)
    session.add(SupportGroup(name="Network Ops"))
    session.flush()
    return users


@pytest.fixture
def ticket(session: Session, agents: list[User]) -> Ticket:
    row = Ticket(
        number="INC-T73", type="incident", title="VPN", description="VPN", requester_id=agents[0].id
    )
    session.add(row)
    session.flush()
    return row


@pytest.fixture
def suggestion(session: Session, ticket: Ticket) -> AISuggestionRecord:
    return save_suggestion(session, ticket.id, classified(), answered())


def votes(session: Session) -> list[AIFeedbackRecord]:
    return list(session.scalars(select(AIFeedbackRecord)))


def test_thumbs_up_is_counted(session, ticket, suggestion, agents) -> None:
    result = give_feedback(session, ticket.id, suggestion.id, agents[0].id, UP)

    assert (result.feedback.up, result.feedback.down, result.feedback.mine) == (1, 0, UP)
    AISuggestion.model_validate(result.model_dump())


def test_voting_again_changes_the_vote(session, ticket, suggestion, agents) -> None:
    give_feedback(session, ticket.id, suggestion.id, agents[0].id, UP)

    result = give_feedback(session, ticket.id, suggestion.id, agents[0].id, DOWN, "Wrong steps")

    assert (result.feedback.up, result.feedback.down, result.feedback.mine) == (0, 1, DOWN)
    [vote] = votes(session)
    assert vote.comment == "Wrong steps"


def test_each_agent_has_one_vote(session, ticket, suggestion, agents) -> None:
    give_feedback(session, ticket.id, suggestion.id, agents[0].id, UP)

    result = give_feedback(session, ticket.id, suggestion.id, agents[1].id, DOWN)

    assert (result.feedback.up, result.feedback.down, result.feedback.mine) == (1, 1, DOWN)


def test_secrets_in_the_comment_are_masked(session, ticket, suggestion, agents) -> None:
    give_feedback(
        session, ticket.id, suggestion.id, agents[0].id, DOWN, "user said password: Summer2026!"
    )

    [vote] = votes(session)
    assert "Summer2026" not in vote.comment and "[SECRET]" in vote.comment
    entry = session.scalar(select(AuditLog).where(AuditLog.action == "ai_suggestion.feedback"))
    assert "Summer2026" not in entry.details


def test_feedback_is_audited(session, ticket, suggestion, agents) -> None:
    give_feedback(session, ticket.id, suggestion.id, agents[0].id, UP)
    give_feedback(session, ticket.id, suggestion.id, agents[0].id, DOWN)

    entries = list(
        session.scalars(select(AuditLog).where(AuditLog.action == "ai_suggestion.feedback"))
    )
    details = [json.loads(e.details) for e in entries]
    assert [(d["rating"], d["previous"]) for d in details] == [("up", None), ("down", "up")]
    assert details[0]["prompt_version"] == "classify_v1+rag_v1"
    assert entries[0].actor_id == agents[0].id


@pytest.mark.parametrize("status", ["pending", "failed"])
def test_nothing_to_rate_is_409(session, ticket, agents, status) -> None:
    record = AISuggestionRecord(
        ticket_id=ticket.id,
        status=status,
        status_reason="llm_error" if status == "failed" else None,
    )
    session.add(record)
    session.flush()

    with pytest.raises(FeedbackError) as info:
        give_feedback(session, ticket.id, record.id, agents[0].id, UP)
    assert info.value.status_code == 409


def test_suggestion_of_another_ticket_is_409(session, ticket, suggestion, agents) -> None:
    other = Ticket(
        number="INC-T73B", type="incident", title="x", description="x", requester_id=agents[0].id
    )
    session.add(other)
    session.flush()

    with pytest.raises(FeedbackError) as info:
        give_feedback(session, other.id, suggestion.id, agents[0].id, UP)
    assert info.value.status_code == 409


def test_missing_ticket_is_404(session, agents) -> None:
    with pytest.raises(FeedbackError) as info:
        give_feedback(session, 999_999, 1, agents[0].id, UP)
    assert info.value.status_code == 404


# --- Endpoints ----------------------------------------------------------------------------


@pytest.fixture
def client(session: Session, agents: list[User]) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[current_user] = lambda: agents[0]
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_feedback_endpoint_and_get_show_the_votes(client, ticket, suggestion) -> None:
    url = f"/tickets/{ticket.id}/ai-suggestion"

    response = client.post(f"{url}/feedback", json={"suggestion_id": suggestion.id, "rating": "up"})

    assert response.status_code == 200
    assert response.json()["feedback"] == {"up": 1, "down": 0, "mine": "up"}
    assert client.get(url).json()["feedback"] == {"up": 1, "down": 0, "mine": "up"}


def test_get_without_votes_shows_zero(client, ticket, suggestion) -> None:
    feedback = client.get(f"/tickets/{ticket.id}/ai-suggestion").json()["feedback"]

    assert feedback == {"up": 0, "down": 0, "mine": None}


@pytest.mark.parametrize(
    "body",
    [{"rating": "sideways"}, {"rating": "up", "comment": "x" * 501}, {"rating": "up", "extra": 1}],
)
def test_invalid_feedback_is_422(client, ticket, suggestion, body) -> None:
    body = {"suggestion_id": suggestion.id, **body}

    assert client.post(f"/tickets/{ticket.id}/ai-suggestion/feedback", json=body).status_code == 422


def test_employees_cannot_give_feedback(client, ticket, suggestion) -> None:
    app.dependency_overrides[current_user] = lambda: User(
        id=1, role="employee", name="e", email="e"
    )

    response = client.post(
        f"/tickets/{ticket.id}/ai-suggestion/feedback",
        json={"suggestion_id": suggestion.id, "rating": "up"},
    )

    assert response.status_code == 403
