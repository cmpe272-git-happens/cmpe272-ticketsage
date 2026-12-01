"""RAG retrieval, saving AI suggestions and GET /tickets/{id}/ai-suggestion, on real Postgres.

Each test runs inside a transaction that is rolled back, so the database is left unchanged.
Skipped if Postgres isn't reachable. Fake embedder and fake LLM: no model download, no network.
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.ai.classify import ClassifyResult, build_ticket_text
from app.ai.llm.fake import FakeLLM
from app.ai.rag import RagResult, fake_rag_reply, retrieve_sources, suggest_resolution
from app.ai.schemas import AISuggestion, KBSource, StatusReason
from app.ai.suggestions import latest_suggestion, save_suggestion
from app.db import Base, engine, get_db
from app.kb.chunking import parse_document
from app.kb.ingest import create_kb_tables, ingest_documents
from app.main import app
from app.models.ai import AIFeedbackRecord, AISuggestionRecord
from app.models.core import SupportGroup, Ticket, User
from app.models.kb import KBDocument
from app.pii import mask_pii
from app.security import current_user
from app.taxonomy import AISuggestionStatus, Role, TicketCategory, TicketPriority
from tests.test_kb_ingest_search import VPN_DOC, FakeEmbedder

RUNBOOK_DOC = """---
id: KB-9003
title: VPN gateway restart runbook
type: guide
category: network
support_group: Network Ops
audience: agents
keywords: vpn, gateway
---

# VPN gateway restart runbook

## Steps
Restart the VPN gateway when VPN authentication failed for many users.
"""

TABLES = [t.__table__ for t in (SupportGroup, User, Ticket, AISuggestionRecord, AIFeedbackRecord)]
TICKET_TEXT = mask_pii(
    build_ticket_text("VPN not connecting", "VPN authentication failed", "incident")
)


@pytest.fixture
def session() -> Iterator[Session]:
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("Postgres is not reachable")
    transaction = connection.begin()
    create_kb_tables(connection)
    Base.metadata.create_all(connection, tables=TABLES)
    db = Session(bind=connection, join_transaction_mode="create_savepoint")
    db.execute(delete(KBDocument))  # start empty; undone by the rollback below
    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def ticket(session: Session) -> Ticket:
    session.add(SupportGroup(name="Network Ops"))
    user = User(name="Agent", email="agent@test.local", password_hash="x", role="agent")
    session.add(user)
    session.flush()
    row = Ticket(
        number="INC-TEST", type="incident", title="VPN", description="VPN", requester_id=user.id
    )
    session.add(row)
    session.flush()
    return row


def classified(**overrides: object) -> ClassifyResult:
    values = {
        "status": AISuggestionStatus.READY,
        "status_reason": None,
        "category": TicketCategory.NETWORK,
        "priority": TicketPriority.HIGH,
        "support_group": "Network Ops",
        "confidence": 0.9,
        "model": "test-model",
        "prompt_version": "classify_v1",
        "attempts": 1,
        "input_tokens": 100,
        "output_tokens": 10,
        "latency_ms": 5.0,
    }
    values.update(overrides)
    return ClassifyResult(**values)


def answered(**overrides: object) -> RagResult:
    values = {
        "status": AISuggestionStatus.READY,
        "status_reason": None,
        "answer": "Sign out of the VPN app and sign in again.",
        "sources": (KBSource(doc_id="KB-0001", title="VPN", section="Fix", score=0.74),),
        "model": "test-model",
        "prompt_version": "rag_v1",
        "attempts": 1,
        "input_tokens": 1000,
        "output_tokens": 50,
        "latency_ms": 7.0,
    }
    values.update(overrides)
    return RagResult(**values)


# --- Retrieval ----------------------------------------------------------------------------


def test_agents_get_agent_only_documents_and_full_text(session: Session) -> None:
    ingest_documents(
        session, [parse_document(VPN_DOC), parse_document(RUNBOOK_DOC)], FakeEmbedder()
    )

    sources = retrieve_sources(session, TICKET_TEXT, FakeEmbedder(), role=Role.AGENT)

    assert {s.doc_id for s in sources} == {"KB-9001", "KB-9003"}
    vpn = next(s for s in sources if s.doc_id == "KB-9001")
    # The whole document, not only the best-matching section.
    assert "## Symptoms" in vpn.body and "## Fix" in vpn.body


def test_employees_never_get_agent_only_documents(session: Session) -> None:
    ingest_documents(
        session, [parse_document(VPN_DOC), parse_document(RUNBOOK_DOC)], FakeEmbedder()
    )
    llm = FakeLLM([fake_rag_reply])

    result = suggest_resolution(session, TICKET_TEXT, FakeEmbedder(), llm, role=Role.EMPLOYEE)

    assert [s.doc_id for s in result.sources] == ["KB-9001"]
    assert "KB-9003" not in llm.calls[0].user.text


def test_unrelated_ticket_gets_no_sources_and_no_llm_call(session: Session) -> None:
    ingest_documents(session, [parse_document(VPN_DOC)], FakeEmbedder())
    llm = FakeLLM([fake_rag_reply])
    unrelated = mask_pii(build_ticket_text("Coffee", "The kitchen coffee machine", "request"))

    result = suggest_resolution(session, unrelated, FakeEmbedder(), llm, role=Role.AGENT)

    assert result.status_reason == StatusReason.NO_RELEVANT_SOURCES
    assert llm.calls == []


# --- Saving -------------------------------------------------------------------------------


def test_saved_suggestion_matches_the_contract(session: Session, ticket: Ticket) -> None:
    save_suggestion(session, ticket.id, classified(), answered())

    suggestion = latest_suggestion(session, ticket.id)

    assert suggestion.status == AISuggestionStatus.READY
    assert suggestion.classification.support_group.name == "Network Ops"
    assert suggestion.resolution.sources[0].doc_id == "KB-0001"
    assert suggestion.prompt_version == "classify_v1+rag_v1"
    assert suggestion.model == "test-model"
    AISuggestion.model_validate(suggestion.model_dump())


def test_no_kb_answer_turns_ready_into_needs_review(session: Session, ticket: Ticket) -> None:
    rag = answered(
        status=AISuggestionStatus.NEEDS_REVIEW,
        status_reason=StatusReason.NO_RELEVANT_SOURCES,
        answer=None,
        sources=(),
    )
    save_suggestion(session, ticket.id, classified(), rag)

    suggestion = latest_suggestion(session, ticket.id)

    assert suggestion.status == AISuggestionStatus.NEEDS_REVIEW
    assert suggestion.status_reason == StatusReason.NO_RELEVANT_SOURCES
    assert suggestion.classification is not None
    assert suggestion.resolution is None


def test_low_confidence_reason_wins_over_missing_sources(session: Session, ticket: Ticket) -> None:
    low = classified(
        status=AISuggestionStatus.NEEDS_REVIEW,
        status_reason=StatusReason.LOW_CONFIDENCE,
        confidence=0.4,
    )
    rag = answered(
        status=AISuggestionStatus.NEEDS_REVIEW,
        status_reason=StatusReason.NO_RELEVANT_SOURCES,
        answer=None,
        sources=(),
    )
    save_suggestion(session, ticket.id, low, rag)

    assert latest_suggestion(session, ticket.id).status_reason == StatusReason.LOW_CONFIDENCE


def test_failed_rag_keeps_the_classification(session: Session, ticket: Ticket) -> None:
    rag = answered(
        status=AISuggestionStatus.FAILED,
        status_reason=StatusReason.LLM_ERROR,
        answer=None,
        sources=(),
    )
    save_suggestion(session, ticket.id, classified(), rag)

    suggestion = latest_suggestion(session, ticket.id)

    assert suggestion.status == AISuggestionStatus.READY
    assert suggestion.resolution is None


def test_failed_classification_saves_no_results(session: Session, ticket: Ticket) -> None:
    failed = classified(
        status=AISuggestionStatus.FAILED,
        status_reason=StatusReason.LLM_ERROR,
        category=None,
        priority=None,
        support_group=None,
        confidence=None,
    )
    save_suggestion(session, ticket.id, failed, answered())

    suggestion = latest_suggestion(session, ticket.id)

    assert suggestion.status == AISuggestionStatus.FAILED
    assert suggestion.classification is None and suggestion.resolution is None


def test_latest_suggestion_wins(session: Session, ticket: Ticket) -> None:
    save_suggestion(session, ticket.id, classified(confidence=0.7))
    save_suggestion(session, ticket.id, classified(confidence=0.95))

    assert latest_suggestion(session, ticket.id).classification.confidence == 0.95


def test_pending_for_too_long_is_shown_as_timed_out(session: Session, ticket: Ticket) -> None:
    session.add(AISuggestionRecord(ticket_id=ticket.id, status="pending"))
    session.flush()
    later = datetime.now(UTC) + timedelta(minutes=5)

    suggestion = latest_suggestion(session, ticket.id, now=later)

    assert suggestion.status == AISuggestionStatus.FAILED
    assert suggestion.status_reason == StatusReason.TIMED_OUT


# --- GET /tickets/{id}/ai-suggestion ------------------------------------------------------


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def as_role(role: str) -> None:
    app.dependency_overrides[current_user] = lambda: User(id=1, role=role, name="u", email="u")


def test_agent_gets_the_latest_suggestion(
    client: TestClient, session: Session, ticket: Ticket
) -> None:
    save_suggestion(session, ticket.id, classified(), answered())
    as_role("agent")

    response = client.get(f"/tickets/{ticket.id}/ai-suggestion")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["resolution"]["sources"][0]["doc_id"] == "KB-0001"


def test_ticket_without_suggestion_is_404(client: TestClient, ticket: Ticket) -> None:
    as_role("agent")

    assert client.get(f"/tickets/{ticket.id}/ai-suggestion").status_code == 404
    assert client.get("/tickets/999999/ai-suggestion").status_code == 404


def test_employees_cannot_see_ai_suggestions(
    client: TestClient, session: Session, ticket: Ticket
) -> None:
    save_suggestion(session, ticket.id, classified(), answered())
    as_role("employee")

    assert client.get(f"/tickets/{ticket.id}/ai-suggestion").status_code == 403
