"""Semantic search over the knowledge base (top-k chunks by cosine similarity)."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.kb.embeddings import Embedder
from app.models.kb import KBChunk, KBDocument

DEFAULT_TOP_K = 5


@dataclass(frozen=True)
class SearchResult:
    """A KB chunk that matched the query. ``score`` is cosine similarity (1.0 = identical)."""

    doc_key: str
    title: str
    heading: str
    content: str
    score: float


def search_kb(
    session: Session, query: str, embedder: Embedder, k: int = DEFAULT_TOP_K
) -> list[SearchResult]:
    """Return the ``k`` chunks most similar to ``query``, best match first.

    Several results can come from the same document.
    """
    if k < 1:
        raise ValueError("k must be at least 1")
    if not query.strip():
        raise ValueError("query must not be empty")

    [query_vector] = embedder.embed([query])
    distance = KBChunk.embedding.cosine_distance(query_vector).label("distance")
    rows = session.execute(
        select(KBDocument.doc_key, KBDocument.title, KBChunk.heading, KBChunk.content, distance)
        .join(KBDocument, KBChunk.document_id == KBDocument.id)
        .order_by(distance)
        .limit(k)
    ).all()
    return [
        SearchResult(
            doc_key=row.doc_key,
            title=row.title,
            heading=row.heading,
            content=row.content,
            score=1.0 - row.distance,
        )
        for row in rows
    ]
