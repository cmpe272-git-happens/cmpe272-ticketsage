"""Ingestion and search tests against a real Postgres + pgvector database.

Each test runs inside a transaction that is rolled back, so the database is left
unchanged. Tests are skipped if Postgres isn't reachable. A fake embedder is used,
so no model download is needed.
"""

import math
import re
import zlib
from collections.abc import Iterator, Sequence

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import engine
from app.kb.chunking import parse_document
from app.kb.ingest import create_kb_tables, ingest_documents, prune_documents
from app.kb.search import search_kb
from app.models.kb import EMBEDDING_DIM, KBChunk, KBDocument
from app.taxonomy import Role

VPN_DOC = """---
id: KB-9001
title: VPN not connecting
type: guide
category: network
support_group: Network Ops
keywords: vpn, password
---

# VPN not connecting

## Symptoms
VPN authentication failed after a password change.

## Fix
Sign out of the VPN app and sign in with the new password.
"""

PRINTER_DOC = """---
id: KB-9002
title: Printer not working
type: guide
category: hardware
support_group: Service Desk
keywords: printer, queue
---

# Printer not working

## Symptoms
Printer shows offline and jobs are stuck in the queue.

## Fix
Cancel the print queue and print again.
"""


class FakeEmbedder:
    """Deterministic bag-of-words embedder: texts sharing words get similar vectors."""

    def __init__(self, dim: int = EMBEDDING_DIM, model_id: str = "fake-embedder@1") -> None:
        self.dim = dim
        self.calls = 0
        self.model_id = model_id

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        vectors = []
        for text in texts:
            vector = [0.0] * self.dim
            for word in re.findall(r"[a-z]+", text.lower()):
                vector[zlib.crc32(word.encode()) % self.dim] += 1.0
            norm = math.sqrt(sum(x * x for x in vector)) or 1.0
            vectors.append([x / norm for x in vector])
        return vectors


@pytest.fixture
def session() -> Iterator[Session]:
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.skip("Postgres is not reachable")
    transaction = connection.begin()
    create_kb_tables(connection)
    db = Session(bind=connection, join_transaction_mode="create_savepoint")
    db.execute(delete(KBDocument))  # start empty; undone by the rollback below
    try:
        yield db
    finally:
        db.close()
        transaction.rollback()
        connection.close()


def chunk_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(KBChunk))


def test_ingest_stores_documents_and_chunks(session):
    docs = [parse_document(VPN_DOC), parse_document(PRINTER_DOC)]

    stats = ingest_documents(session, docs, FakeEmbedder())

    assert stats.documents == 2
    assert stats.chunks == 4
    assert session.scalar(select(func.count()).select_from(KBDocument)) == 2
    assert chunk_count(session) == 4


def test_ingest_is_safe_to_rerun(session):
    docs = [parse_document(VPN_DOC), parse_document(PRINTER_DOC)]

    ingest_documents(session, docs, FakeEmbedder())
    ingest_documents(session, docs, FakeEmbedder())

    assert session.scalar(select(func.count()).select_from(KBDocument)) == 2
    assert chunk_count(session) == 4


def test_ingest_replaces_chunks_when_document_changes(session):
    ingest_documents(session, [parse_document(VPN_DOC)], FakeEmbedder())
    changed = VPN_DOC.replace("title: VPN not connecting", "title: VPN problems").split("## Fix")[0]

    ingest_documents(session, [parse_document(changed)], FakeEmbedder())

    doc = session.scalar(select(KBDocument).where(KBDocument.doc_key == "KB-9001"))
    assert doc.title == "VPN problems"
    assert chunk_count(session) == 1


def test_ingest_rejects_wrong_embedding_size(session):
    with pytest.raises(ValueError, match="384 dimensions"):
        ingest_documents(session, [parse_document(VPN_DOC)], FakeEmbedder(dim=10))


def test_search_returns_best_match_first(session):
    docs = [parse_document(VPN_DOC), parse_document(PRINTER_DOC)]
    ingest_documents(session, docs, FakeEmbedder())

    results = search_kb(session, "vpn password failed", FakeEmbedder(), role="employee")

    assert results[0].doc_key == "KB-9001"
    assert results[0].title == "VPN not connecting"
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)


def test_search_returns_at_most_k_results(session):
    docs = [parse_document(VPN_DOC), parse_document(PRINTER_DOC)]
    ingest_documents(session, docs, FakeEmbedder())

    assert len(search_kb(session, "printer offline", FakeEmbedder(), role="agent", k=2)) == 2
    assert len(search_kb(session, "printer offline", FakeEmbedder(), role="agent")) == 4  # all


@pytest.mark.parametrize(("query", "k"), [("vpn", 0), ("   ", 5)])
def test_search_rejects_bad_input(session, query, k):
    with pytest.raises(ValueError):
        search_kb(session, query, FakeEmbedder(), role="employee", k=k)


def test_prune_removes_documents_no_longer_in_kb(session):
    ingest_documents(
        session, [parse_document(VPN_DOC), parse_document(PRINTER_DOC)], FakeEmbedder()
    )

    pruned = prune_documents(session, keep_doc_keys={"KB-9001"})

    assert pruned == ["KB-9002"]
    assert session.scalar(select(func.count()).select_from(KBDocument)) == 1
    assert chunk_count(session) == 2  # the printer doc's chunks are gone too


def test_prune_keeps_documents_from_other_sources(session):
    resolved = PRINTER_DOC.replace("type: guide", "type: resolved_ticket").replace(
        "KB-9002", "RT-0001"
    )
    ingest_documents(session, [parse_document(VPN_DOC), parse_document(resolved)], FakeEmbedder())

    pruned = prune_documents(session, keep_doc_keys={"KB-9001"})

    assert pruned == []
    assert session.scalar(select(func.count()).select_from(KBDocument)) == 2


def test_prune_refuses_to_delete_everything(session):
    ingest_documents(session, [parse_document(VPN_DOC)], FakeEmbedder())

    with pytest.raises(ValueError, match="Refusing to prune"):
        prune_documents(session, keep_doc_keys=set())


def test_prune_by_prefix_removes_file_tickets_but_keeps_feedback_tickets(session):
    file_ticket = PRINTER_DOC.replace("type: guide", "type: resolved_ticket").replace(
        "KB-9002", "RT-9001"
    )
    old_file_ticket = file_ticket.replace("RT-9001", "RT-9002")
    feedback_ticket = file_ticket.replace("RT-9001", "FB-9001")
    docs = [parse_document(d) for d in (file_ticket, old_file_ticket, feedback_ticket)]
    ingest_documents(session, docs, FakeEmbedder())

    pruned = prune_documents(
        session, {"RT-9001"}, source_types=("resolved_ticket",), key_prefix="RT-"
    )

    assert pruned == ["RT-9002"]
    keys = set(session.scalars(select(KBDocument.doc_key)))
    assert keys == {"RT-9001", "FB-9001"}


def test_ingest_masks_pii_before_storing_and_logs_counts_only(session, caplog):
    leaky = VPN_DOC.replace(
        "VPN authentication failed after a password change.",
        "VPN fails for priya@corp.example, password: hunter2.",
    )

    with caplog.at_level("WARNING", logger="app.kb.ingest"):
        stats = ingest_documents(session, [parse_document(leaky)], FakeEmbedder())

    contents = " ".join(session.scalars(select(KBChunk.content)))
    assert "priya@corp.example" not in contents and "hunter2" not in contents
    assert "[EMAIL]" in contents and "[SECRET]" in contents
    assert stats.masked == 2
    assert "KB-9001" in caplog.text
    assert "priya@corp.example" not in caplog.text and "hunter2" not in caplog.text


RUNBOOK_DOC = (
    VPN_DOC.replace("KB-9001", "KB-9003")
    .replace("type: guide", "type: guide\naudience: agents")
    .replace("title: VPN not connecting", "title: VPN gateway runbook")
)


def ingest_mixed_audiences(session):
    resolved = PRINTER_DOC.replace("type: guide", "type: resolved_ticket\naudience: agents")
    docs = [VPN_DOC, RUNBOOK_DOC, resolved.replace("KB-9002", "RT-9001")]
    ingest_documents(session, [parse_document(d) for d in docs], FakeEmbedder())


def test_employee_never_gets_agents_content(session):
    ingest_mixed_audiences(session)

    for query in ["vpn password failed", "printer offline queue", "gateway runbook", "anything"]:
        results = search_kb(session, query, FakeEmbedder(), role=Role.EMPLOYEE, k=20)
        assert {r.audience for r in results} <= {"everyone"}
        assert {r.doc_key for r in results} <= {"KB-9001"}


@pytest.mark.parametrize("role", [Role.AGENT, Role.ADMIN, "agent", "admin"])
def test_agents_and_admins_get_everything(session, role):
    ingest_mixed_audiences(session)

    results = search_kb(session, "vpn printer runbook", FakeEmbedder(), role=role, k=20)

    assert {r.doc_key for r in results} == {"KB-9001", "KB-9003", "RT-9001"}


@pytest.mark.parametrize("role", ["manager", "Employee", "", None])
def test_unknown_role_is_rejected(session, role):
    with pytest.raises(ValueError, match="Unknown role"):
        search_kb(session, "vpn", FakeEmbedder(), role=role)


def test_role_is_required(session):
    with pytest.raises(TypeError):
        search_kb(session, "vpn", FakeEmbedder())  # no role


def test_ingest_stores_audience(session):
    ingest_mixed_audiences(session)

    audiences = dict(session.execute(select(KBDocument.doc_key, KBDocument.audience)).all())
    assert audiences == {"KB-9001": "everyone", "KB-9003": "agents", "RT-9001": "agents"}


def test_unchanged_documents_are_not_re_embedded(session):
    docs = [parse_document(VPN_DOC), parse_document(PRINTER_DOC)]
    ingest_documents(session, docs, FakeEmbedder())
    embedder = FakeEmbedder()

    stats = ingest_documents(session, docs, embedder)

    assert embedder.calls == 0
    assert stats.skipped == 2
    assert stats.chunks == 0
    assert chunk_count(session) == 4  # nothing was deleted


def test_changed_document_is_re_embedded_with_a_new_hash(session):
    ingest_documents(session, [parse_document(VPN_DOC)], FakeEmbedder())
    old_hash = session.scalar(select(KBDocument.content_hash))
    embedder = FakeEmbedder()

    changed = VPN_DOC.replace("Sign out of the VPN app", "Quit the VPN app")
    stats = ingest_documents(session, [parse_document(changed)], embedder)

    assert embedder.calls == 1
    assert stats.skipped == 0
    new_hash = session.scalar(select(KBDocument.content_hash))
    assert new_hash != old_hash and len(new_hash) == 64


def test_search_results_carry_the_document_version(session):
    ingest_documents(session, [parse_document(VPN_DOC)], FakeEmbedder())
    stored = session.scalar(select(KBDocument.content_hash))

    [first, *_] = search_kb(session, "vpn", FakeEmbedder(), role="employee")

    assert first.content_hash == stored


def test_chunks_record_the_embedding_model(session):
    ingest_documents(session, [parse_document(VPN_DOC)], FakeEmbedder(model_id="model-a@1"))

    assert set(session.scalars(select(KBChunk.embedding_model))) == {"model-a@1"}


def test_new_embedding_model_re_embeds_unchanged_documents(session):
    docs = [parse_document(VPN_DOC)]
    ingest_documents(session, docs, FakeEmbedder(model_id="model-a@1"))
    upgraded = FakeEmbedder(model_id="model-a@2")

    stats = ingest_documents(session, docs, upgraded)

    assert upgraded.calls == 1 and stats.skipped == 0
    assert set(session.scalars(select(KBChunk.embedding_model))) == {"model-a@2"}


def test_search_logs_counts_but_never_the_query(session, caplog):
    ingest_documents(session, [parse_document(VPN_DOC)], FakeEmbedder())
    query = "vpn broken for priya at home"

    with caplog.at_level("INFO", logger="app.kb.search"):
        search_kb(session, query, FakeEmbedder(), role="agent")

    assert "KB search as agent" in caplog.text
    assert query not in caplog.text and "priya" not in caplog.text
