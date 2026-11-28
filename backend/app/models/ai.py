"""AI suggestions: what the AI proposed for a ticket, and what the agent decided.

One row per AI run on a ticket; the API shows the latest one (docs/ai-api.md).
"""

from datetime import datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.models.kb import EMBEDDING_DIM


class AISuggestionRecord(Base):
    """Named ...Record so it isn't confused with the API model app.ai.schemas.AISuggestion."""

    __tablename__ = "ai_suggestions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'ready', 'needs_review', 'failed')",
            name="ck_ai_suggestions_status",
        ),
        CheckConstraint(
            "decision IS NULL OR decision IN ('accepted', 'overridden')",
            name="ck_ai_suggestions_decision",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_ai_suggestions_confidence",
        ),
        # The latest suggestion for a ticket.
        Index("ix_ai_suggestions_ticket_latest", "ticket_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20))
    status_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)

    # Classification
    category: Mapped[str | None] = mapped_column(String(30), nullable=True)
    priority: Mapped[str | None] = mapped_column(String(20), nullable=True)
    support_group_id: Mapped[int | None] = mapped_column(
        ForeignKey("support_groups.id"), nullable=True
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Resolution (RAG): the answer and the documents it cites, as app.ai.schemas.KBSource.
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    sources: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list, server_default="[]")

    # How it was made, for the audit trail and the cost report.
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # The agent's decision (#49)
    decision: Mapped[str | None] = mapped_column(String(20), nullable=True)
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TicketEmbedding(Base):
    """The meaning of a ticket as a vector, for duplicate detection (#70).

    Made by the AI worker from the masked ticket text (title + description), with the same
    model as the knowledge base.
    """

    __tablename__ = "ticket_embeddings"
    __table_args__ = (
        Index(
            "ix_ticket_embeddings_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), primary_key=True
    )
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIM))
    embedding_model: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AIFeedbackRecord(Base):
    """An agent's thumbs up / down on a suggestion. One per agent; voting again replaces it."""

    __tablename__ = "ai_feedback"
    __table_args__ = (
        CheckConstraint("rating IN ('up', 'down')", name="ck_ai_feedback_rating"),
        UniqueConstraint("suggestion_id", "user_id", name="uq_ai_feedback_suggestion_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    suggestion_id: Mapped[int] = mapped_column(
        ForeignKey("ai_suggestions.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    rating: Mapped[str] = mapped_column(String(10))
    # Secrets are masked before saving (app.pii.mask_secrets).
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SelfServiceEvent(Base):
    """A self-service answer shown on the New ticket form, or "That fixed it" clicked (#186).

    Only who, which KB articles and when: never the employee's text (nothing was submitted,
    and it can contain personal data). Deflection rate = solved / shown.
    """

    __tablename__ = "self_service_events"
    __table_args__ = (
        CheckConstraint("kind IN ('shown', 'solved')", name="ck_self_service_events_kind"),
        Index("ix_self_service_events_kind_created", "kind", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    # KB document ids, e.g. ["KB-0001"].
    doc_ids: Mapped[list[str]] = mapped_column(JSONB, default=list, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
