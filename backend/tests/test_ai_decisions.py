"""Accept / override AI suggestions (POST /tickets/{id}/ai-suggestion/...), on real Postgres.

Each test runs inside a transaction that is rolled back. Skipped if Postgres isn't reachable.
"""

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.ai.decisions import DecisionError, decide
from app.ai.schemas import AISuggestion, OverrideRequest, StatusReason
from app.ai.suggestions import save_suggestion
from app.db import Base, engine, get_db
from app.main import app
from app.models.ai import AIFeedbackRecord, AISuggestionRecord
from app.models.core import AuditLog, SLAPolicy, SupportGroup, Ticket, User
from app.security import current_user
from app.services.tickets import audit
from app.taxonomy import AISuggestionStatus, TicketCategory, TicketPriority
from tests.test_ai_suggestions import answered, classified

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
    )
]
CREATED = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)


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
def groups(session: Session) -> dict[str, int]:
    names = ["Network Ops", "Service Desk"]
    rows = [SupportGroup(name=n) for n in names]
    session.add_all(rows)
    for priority, minutes in (("high", 480), ("critical", 240)):
        if session.scalar(select(SLAPolicy).where(SLAPolicy.priority == priority)) is None:
            session.add(
                SLAPolicy(priority=priority, response_minutes=60, resolution_minutes=minutes)
            )
    session.flush()
    return {r.name: r.id for r in rows}


@pytest.fixture
def agent(session: Session) -> User:
    user = User(name="Agent", email="agent-49@test.local", password_hash="x", role="agent")
    session.add(user)
    session.flush()
    return user


@pytest.fixture
def ticket(session: Session, agent: User) -> Ticket:
    row = Ticket(
        number="INC-T49",
        type="incident",
        title="VPN",
        description="VPN",
        requester_id=agent.id,
        created_at=CREATED,
    )
    session.add(row)
    session.flush()
    return row


@pytest.fixture
def suggestion(session: Session, ticket: Ticket, groups: dict[str, int]) -> AISuggestionRecord:
    record = save_suggestion(session, ticket.id, classified(), answered())
    record.created_at = CREATED + timedelta(seconds=5)
    session.flush()
    return record


def audit_entries(session: Session, ticket: Ticket) -> list[AuditLog]:
    return list(
        session.scalars(
            select(AuditLog).where(AuditLog.entity_id == ticket.id).order_by(AuditLog.id)
        )
    )


def override_request(suggestion_id: int, group_id: int, **values: object) -> OverrideRequest:
    return OverrideRequest(
        suggestion_id=suggestion_id,
        category=values.get("category", TicketCategory.ACCESS),
        priority=values.get("priority", TicketPriority.CRITICAL),
        support_group_id=group_id,
        note=values.get("note", "Whole sales team is locked out"),
    )


def expect_error(status_code: int, *args: object, **kwargs: object) -> None:
    with pytest.raises(DecisionError) as info:
        decide(*args, **kwargs)
    assert info.value.status_code == status_code


# --- Accept -------------------------------------------------------------------------------


def test_accept_applies_the_ai_values(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User, groups: dict
) -> None:
    outcome = decide(session, ticket.id, suggestion.id, agent.id)

    assert (ticket.category, ticket.priority, ticket.group_id) == (
        "network",
        "high",
        groups["Network Ops"],
    )
    assert outcome.suggestion.decision == "accepted"
    assert outcome.suggestion.decided_by == agent.id
    assert outcome.group_changed
    AISuggestion.model_validate(outcome.suggestion.model_dump())


def test_accept_sets_the_sla_for_the_new_priority(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User
) -> None:
    decide(session, ticket.id, suggestion.id, agent.id)

    minutes = session.scalar(
        select(SLAPolicy.resolution_minutes).where(SLAPolicy.priority == "high")
    )
    assert ticket.sla_due_at == CREATED + timedelta(minutes=minutes)


def test_accept_writes_the_audit_log(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User
) -> None:
    decide(session, ticket.id, suggestion.id, agent.id)

    entry = audit_entries(session, ticket)[-1]
    details = json.loads(entry.details)
    assert entry.action == "ai_suggestion.accepted"
    assert entry.actor_id == agent.id
    assert details["ai"]["category"] == "network"
    assert details["applied"]["priority"] == "high"
    assert details["previous"] == {"category": None, "priority": None, "group_id": None}
    assert details["prompt_version"] == "classify_v1+rag_v1"


def test_needs_review_can_be_accepted(
    session: Session, ticket: Ticket, agent: User, groups: dict
) -> None:
    low = classified(
        status=AISuggestionStatus.NEEDS_REVIEW, status_reason=StatusReason.LOW_CONFIDENCE
    )
    record = save_suggestion(session, ticket.id, low)

    assert decide(session, ticket.id, record.id, agent.id).suggestion.decision == "accepted"


# --- Override -----------------------------------------------------------------------------


def test_override_applies_the_agent_values_and_keeps_the_ai_ones(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User, groups: dict
) -> None:
    request = override_request(suggestion.id, groups["Service Desk"])

    outcome = decide(session, ticket.id, suggestion.id, agent.id, override=request)

    assert (ticket.category, ticket.priority, ticket.group_id) == (
        "access",
        "critical",
        groups["Service Desk"],
    )
    assert outcome.suggestion.decision == "overridden"
    # The suggestion still shows what the AI said.
    assert outcome.suggestion.classification.category == "network"
    details = json.loads(audit_entries(session, ticket)[-1].details)
    assert details["note"] == "Whole sales team is locked out"
    assert details["ai"]["category"] == "network"
    assert details["applied"]["category"] == "access"


def test_override_with_unknown_group_is_422(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User
) -> None:
    request = override_request(suggestion.id, 999_999)

    expect_error(422, session, ticket.id, suggestion.id, agent.id, override=request)


# --- Conflicts ----------------------------------------------------------------------------


def test_second_decision_is_409(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User
) -> None:
    decide(session, ticket.id, suggestion.id, agent.id)

    expect_error(409, session, ticket.id, suggestion.id, agent.id)
    assert len([e for e in audit_entries(session, ticket) if e.action.startswith("ai_")]) == 1


def test_older_suggestion_is_409(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User
) -> None:
    newer = save_suggestion(session, ticket.id, classified(confidence=0.95))
    newer.created_at = suggestion.created_at + timedelta(seconds=30)
    session.flush()

    expect_error(409, session, ticket.id, suggestion.id, agent.id)


def test_suggestion_of_another_ticket_is_409(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User
) -> None:
    other = Ticket(
        number="INC-T49B", type="incident", title="x", description="x", requester_id=agent.id
    )
    session.add(other)
    session.flush()

    expect_error(409, session, other.id, suggestion.id, agent.id)


@pytest.mark.parametrize("status", ["pending", "failed"])
def test_pending_or_failed_is_409(
    session: Session, ticket: Ticket, agent: User, status: str
) -> None:
    reason = "llm_error" if status == "failed" else None
    record = AISuggestionRecord(ticket_id=ticket.id, status=status, status_reason=reason)
    session.add(record)
    session.flush()

    expect_error(409, session, ticket.id, record.id, agent.id)


def test_timed_out_is_409(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User
) -> None:
    suggestion.status = "pending"
    session.flush()

    later = suggestion.created_at + timedelta(minutes=5)
    expect_error(409, session, ticket.id, suggestion.id, agent.id, now=later)


def test_ticket_edited_after_the_suggestion_is_409(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User
) -> None:
    audit(session, agent.id, "ticket.updated", ticket.id, {"fields": ["priority"]})
    session.flush()

    expect_error(409, session, ticket.id, suggestion.id, agent.id)


def test_unrelated_edit_is_not_stale(
    session: Session, ticket: Ticket, suggestion: AISuggestionRecord, agent: User
) -> None:
    audit(session, agent.id, "ticket.updated", ticket.id, {"fields": ["assignee_id"]})
    session.flush()

    assert decide(session, ticket.id, suggestion.id, agent.id).suggestion.decision == "accepted"


def test_missing_ticket_is_404(session: Session, agent: User) -> None:
    expect_error(404, session, 999_999, 1, agent.id)


# --- Endpoints ----------------------------------------------------------------------------


@pytest.fixture
def client(session: Session, agent: User) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: session
    app.dependency_overrides[current_user] = lambda: agent
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_accept_endpoint(
    client: TestClient,
    ticket: Ticket,
    suggestion: AISuggestionRecord,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent = []
    monkeypatch.setattr("app.api.ai.emit", lambda *args: sent.append(args[0]))

    response = client.post(
        f"/tickets/{ticket.id}/ai-suggestion/accept", json={"suggestion_id": suggestion.id}
    )

    assert response.status_code == 200
    assert response.json()["decision"] == "accepted"
    assert [str(e) for e in sent] == ["TicketAssigned"]
    again = client.post(
        f"/tickets/{ticket.id}/ai-suggestion/accept", json={"suggestion_id": suggestion.id}
    )
    assert again.status_code == 409


def test_override_endpoint_validates_values(
    client: TestClient, ticket: Ticket, suggestion: AISuggestionRecord, groups: dict
) -> None:
    body = {
        "suggestion_id": suggestion.id,
        "category": "coffee",
        "priority": "high",
        "support_group_id": groups["Service Desk"],
    }

    response = client.post(f"/tickets/{ticket.id}/ai-suggestion/override", json=body)

    assert response.status_code == 422


def test_employees_cannot_decide(
    client: TestClient, ticket: Ticket, suggestion: AISuggestionRecord
) -> None:
    app.dependency_overrides[current_user] = lambda: User(
        id=1, role="employee", name="e", email="e"
    )

    response = client.post(
        f"/tickets/{ticket.id}/ai-suggestion/accept", json={"suggestion_id": suggestion.id}
    )

    assert response.status_code == 403
