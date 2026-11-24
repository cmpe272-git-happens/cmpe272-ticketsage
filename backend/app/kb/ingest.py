"""Load KB markdown files and resolved tickets, mask PII, chunk, embed and store them.

Safe to re-run: unchanged documents are skipped (content hash); changed ones are
updated in place and their chunks replaced.
Documents are never deleted unless you pass --prune.

Usage (from backend/; create the tables first with `alembic upgrade head`):
    python -m app.kb.ingest                    # ingest the repo's kb/ folder
    python -m app.kb.ingest --prune            # also remove docs and RT- tickets deleted from kb/
    python -m app.kb.ingest --query "VPN fails after password change"
    python -m app.kb.ingest --create-tables    # tests and quick local checks only (no Alembic)
"""

import argparse
import dataclasses
import hashlib
import json
import logging
import time
from collections import Counter
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Connection, delete, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Base, SessionLocal
from app.kb.chunking import ParsedDocument, chunk_document, load_kb
from app.kb.embeddings import Embedder, SentenceTransformerEmbedder
from app.kb.resolved_tickets import (
    FILE_TICKET_PREFIX,
    RESOLVED_TICKETS_FILE,
    load_resolved_tickets,
)
from app.kb.search import search_kb
from app.models.kb import EMBEDDING_DIM, KBChunk, KBDocument
from app.pii import mask_pii
from app.taxonomy import Role

logger = logging.getLogger("app.kb.ingest")  # fixed name, also when run with -m

# Source types that come from markdown files in kb/. Only these are pruned, so documents
# added another way (e.g. resolved tickets from the feedback loop) are never removed.
FILE_SOURCE_TYPES = ("guide", "policy")


@dataclass(frozen=True)
class IngestStats:
    documents: int
    chunks: int
    masked: int = 0  # personal data or secrets replaced during ingestion
    skipped: int = 0  # unchanged documents that didn't need re-embedding


def content_hash(doc: ParsedDocument) -> str:
    """SHA-256 of everything that ends up in the stored document and its chunks.

    Any change to the text or its metadata changes the hash, so unchanged documents can be
    skipped and AI citations can record exactly which version of a document they used.
    """
    fields = {
        "title": doc.title,
        "source_type": doc.source_type,
        "audience": doc.audience,
        "category": doc.category,
        "support_group": doc.support_group,
        "keywords": list(doc.keywords),
        "body": doc.body,
    }
    payload = json.dumps(fields, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def mask_document(doc: ParsedDocument) -> tuple[ParsedDocument, Counter[str]]:
    """Return a copy of ``doc`` with PII and secrets masked, plus counts per kind.

    Title, keywords and body are masked, because all three end up in search chunks.
    """
    counts: Counter[str] = Counter()

    def mask(text: str) -> str:
        result = mask_pii(text)
        counts.update(result.counts)
        return result.text

    masked = dataclasses.replace(
        doc,
        title=mask(doc.title),
        keywords=tuple(mask(keyword) for keyword in doc.keywords),
        body=mask(doc.body),
    )
    return masked, counts


def default_kb_dir() -> Path:
    """The KB_DIR setting, or the repo's kb/ folder."""
    configured = get_settings().kb_dir
    return Path(configured) if configured else Path(__file__).resolve().parents[3] / "kb"


def create_kb_tables(connection: Connection) -> None:
    """Create the pgvector extension and KB tables if missing.

    For tests and quick local checks only. Real databases get the KB tables from the
    Alembic migration (``alembic upgrade head``), which also records the schema version.
    """
    connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(connection, tables=[KBDocument.__table__, KBChunk.__table__])


def ingest_documents(
    session: Session, docs: Sequence[ParsedDocument], embedder: Embedder
) -> IngestStats:
    """Mask PII, then upsert each document and replace its chunks. The caller commits.

    Raises:
        ValueError: if the embedder returns vectors of the wrong size.
    """
    total_chunks = 0
    total_masked = 0
    skipped = 0
    for original in docs:
        doc, masked_counts = mask_document(original)
        if masked_counts:
            # Counts only: never log the text itself.
            logger.warning("Masked personal data in %s: %s", doc.doc_id, dict(masked_counts))
            total_masked += sum(masked_counts.values())

        doc_hash = content_hash(doc)
        record = session.scalar(select(KBDocument).where(KBDocument.doc_key == doc.doc_id))
        if record is not None and record.content_hash == doc_hash:
            stored_models = set(
                session.scalars(
                    select(KBChunk.embedding_model).where(KBChunk.document_id == record.id)
                )
            )
            if stored_models == {embedder.model_id}:
                skipped += 1
                continue

        chunks = chunk_document(doc)
        vectors = embedder.embed([chunk.content for chunk in chunks])
        if any(len(vector) != EMBEDDING_DIM for vector in vectors):
            raise ValueError(f"{doc.doc_id}: embeddings must have {EMBEDDING_DIM} dimensions")

        if record is None:
            record = KBDocument(doc_key=doc.doc_id)
            session.add(record)
        record.title = doc.title
        record.source_type = doc.source_type
        record.audience = doc.audience
        record.category = doc.category
        record.support_group = doc.support_group
        record.body = doc.body
        record.content_hash = doc_hash
        session.flush()  # assigns record.id for new documents

        session.execute(delete(KBChunk).where(KBChunk.document_id == record.id))
        session.add_all(
            KBChunk(
                document_id=record.id,
                chunk_index=chunk.chunk_index,
                heading=chunk.heading,
                content=chunk.content,
                embedding=vector,
                embedding_model=embedder.model_id,
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        )
        total_chunks += len(chunks)

    session.flush()
    return IngestStats(
        documents=len(docs), chunks=total_chunks, masked=total_masked, skipped=skipped
    )


def prune_documents(
    session: Session,
    keep_doc_keys: Collection[str],
    source_types: Collection[str] = FILE_SOURCE_TYPES,
    key_prefix: str | None = None,
) -> list[str]:
    """Delete documents of ``source_types`` whose key is not in ``keep_doc_keys``.

    With ``key_prefix``, only keys starting with it are considered (e.g. ``RT-`` for
    resolved tickets from the file, so feedback-loop tickets are never pruned).

    Their chunks are removed by the database (ON DELETE CASCADE). The caller commits.
    Returns the deleted document keys, sorted.

    Raises:
        ValueError: if ``keep_doc_keys`` is empty. That usually means a wrong --kb-dir,
            and pruning would delete the whole knowledge base.
    """
    if not keep_doc_keys:
        raise ValueError("Refusing to prune: no documents were loaded (check --kb-dir)")
    query = select(KBDocument.doc_key).where(
        KBDocument.source_type.in_(source_types),
        KBDocument.doc_key.not_in(keep_doc_keys),
    )
    if key_prefix is not None:
        query = query.where(KBDocument.doc_key.startswith(key_prefix, autoescape=True))
    stale = sorted(session.scalars(query))
    if stale:
        session.execute(delete(KBDocument).where(KBDocument.doc_key.in_(stale)))
        session.flush()
    return stale


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest the knowledge base into Postgres.")
    parser.add_argument("--kb-dir", type=Path, default=None, help="Folder with KB markdown files")
    parser.add_argument(
        "--create-tables",
        action="store_true",
        help="Tests and local checks only: create the KB tables without Alembic",
    )
    parser.add_argument(
        "--prune",
        action="store_true",
        help="Also remove docs and RT- tickets that are no longer in the KB folder",
    )
    parser.add_argument("--query", help="After ingesting, print the top 5 matches for this text")
    parser.add_argument(
        "--role",
        choices=[role.value for role in Role],
        default=Role.EMPLOYEE.value,
        help="Role to search as with --query (default: employee)",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=get_settings().log_level.upper(), format="%(levelname)s %(name)s: %(message)s"
    )

    started = time.perf_counter()
    kb_dir = args.kb_dir or default_kb_dir()
    docs = load_kb(kb_dir)
    tickets = [t.to_document() for t in load_resolved_tickets(kb_dir / RESOLVED_TICKETS_FILE)]
    embedder = SentenceTransformerEmbedder()

    with SessionLocal() as session:
        if args.create_tables:
            create_kb_tables(session.connection())
        stats = ingest_documents(session, [*docs, *tickets], embedder)
        pruned: list[str] = []
        if args.prune:
            pruned = prune_documents(session, {doc.doc_id for doc in docs})
            if tickets:  # a missing or empty file never deletes ticket history
                pruned += prune_documents(
                    session,
                    {ticket.doc_id for ticket in tickets},
                    source_types=("resolved_ticket",),
                    key_prefix=FILE_TICKET_PREFIX,
                )
        session.commit()
        # Counts and timings only; never document or query text.
        logger.info(
            "Ingested %d documents and %d resolved tickets from %s: %d chunks re-embedded, "
            "%d unchanged, %d personal data values masked, %.1fs",
            len(docs),
            len(tickets),
            kb_dir,
            stats.chunks,
            stats.skipped,
            stats.masked,
            time.perf_counter() - started,
        )
        if args.prune:
            logger.info("Pruned %d documents: %s", len(pruned), ", ".join(pruned) or "none")

        if args.query:
            # Interactive output for the person running the command, not a log line.
            print(f"\nTop matches for: {args.query} (as {args.role})")
            for result in search_kb(session, args.query, embedder, role=Role(args.role)):
                print(f"  {result.score:.3f}  {result.doc_key}  {result.title} / {result.heading}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
