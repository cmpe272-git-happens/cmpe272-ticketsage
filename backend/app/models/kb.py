"""Knowledge-base tables: documents and their embedded chunks (pgvector)."""

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

# Must match the embedding model's output size (all-MiniLM-L6-v2 -> 384).
EMBEDDING_DIM = 384


class KBDocument(Base):
    """A knowledge-base article (guide, policy or resolved ticket)."""

    __tablename__ = "kb_documents"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('guide', 'policy', 'resolved_ticket')",
            name="ck_kb_documents_source_type",
        ),
        CheckConstraint("audience IN ('everyone', 'agents')", name="ck_kb_documents_audience"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    doc_key: Mapped[str] = mapped_column(String(32), unique=True)  # e.g. "KB-0001"
    title: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(20))
    # "everyone" (employees too) or "agents" (agents and admins only). Enforced in search_kb().
    audience: Mapped[str] = mapped_column(String(16))
    category: Mapped[str] = mapped_column(String(50))
    support_group: Mapped[str] = mapped_column(String(50))
    body: Mapped[str] = mapped_column(Text)
    # SHA-256 of the stored content; identifies the document version cited by the AI.
    content_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class KBChunk(Base):
    """One section of a KB document with its embedding, used for semantic search."""

    __tablename__ = "kb_chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_kb_chunks_document_chunk"),
        Index(
            "ix_kb_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("kb_documents.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer)
    heading: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM))
    # Model and version that produced the vector, e.g. "sentence-transformers/...@<revision>".
    embedding_model: Mapped[str] = mapped_column(String(200))
