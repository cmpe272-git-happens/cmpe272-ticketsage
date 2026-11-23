"""Semantic search over the knowledge base (top-k chunks by cosine similarity).

Every search is made on behalf of a role. Employees only ever get documents for
"everyone"; agents and admins also get "agents" documents (runbooks, resolved tickets).
The filter runs inside the database query, so hidden documents never reach the caller
or the LLM.
"""

import logging
import time
from dataclasses import dataclass
from types import MappingProxyType

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.kb.embeddings import Embedder
from app.models.kb import KBChunk, KBDocument
from app.taxonomy import Role

DEFAULT_TOP_K = 5

logger = logging.getLogger(__name__)

AUDIENCES_FOR_ROLE = MappingProxyType(
    {
        Role.EMPLOYEE: ("everyone",),
        Role.AGENT: ("everyone", "agents"),
        Role.ADMIN: ("everyone", "agents"),
    }
)


@dataclass(frozen=True)
class SearchResult:
    """A KB chunk that matched the query. ``score`` is cosine similarity (1.0 = identical)."""

    doc_key: str
    title: str
    heading: str
    content: str
    score: float
    audience: str
    content_hash: str  # version of the document, for citations


def audiences_for(role: Role | str) -> tuple[str, ...]:
    """The audiences a role may read.

    Raises:
        ValueError: for an unknown role, so a typo can never widen access.
    """
    try:
        return AUDIENCES_FOR_ROLE[Role(role)]
    except ValueError:
        raise ValueError(f"Unknown role {role!r}") from None


def search_kb(
    session: Session,
    query: str,
    embedder: Embedder,
    *,
    role: Role | str,
    k: int = DEFAULT_TOP_K,
) -> list[SearchResult]:
    """Return the ``k`` chunks most similar to ``query`` that ``role`` may see, best first.

    ``role`` is required (no default), so a caller can't forget it. Several results can
    come from the same document.
    """
    audiences = audiences_for(role)
    if k < 1:
        raise ValueError("k must be at least 1")
    if not query.strip():
        raise ValueError("query must not be empty")

    started = time.perf_counter()
    # With the HNSW index, keep scanning until k rows pass the audience filter
    # (pgvector >= 0.8). Without this, a filtered search could return fewer results.
    session.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))

    [query_vector] = embedder.embed([query])
    distance = KBChunk.embedding.cosine_distance(query_vector).label("distance")
    rows = session.execute(
        select(
            KBDocument.doc_key,
            KBDocument.title,
            KBDocument.audience,
            KBDocument.content_hash,
            KBChunk.heading,
            KBChunk.content,
            distance,
        )
        .join(KBDocument, KBChunk.document_id == KBDocument.id)
        .where(KBDocument.audience.in_(audiences))
        .order_by(distance)
        .limit(k)
    ).all()
    results = [
        SearchResult(
            doc_key=row.doc_key,
            title=row.title,
            heading=row.heading,
            content=row.content,
            score=1.0 - row.distance,
            audience=row.audience,
            content_hash=row.content_hash,
        )
        for row in rows
    ]
    # Never log the query: it can contain personal data. Counts and timings only.
    logger.info(
        "KB search as %s: %d of %d results, top score %.3f, %.0f ms",
        Role(role).value,
        len(results),
        k,
        results[0].score if results else 0.0,
        (time.perf_counter() - started) * 1000,
    )
    return results
