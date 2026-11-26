"""Store AI results in ai_suggestions and read them back in the API contract's shape.

pending = start_suggestion(session, ticket_id)   # the AI panel shows "AI is analysing"
session.commit()
save_suggestion(session, ticket_id, classify_result, rag_result, record=pending)
session.commit()  # the caller (the AI worker, app.workers.ai) owns the transaction

latest_suggestion(session, ticket_id)  # -> app.ai.schemas.AISuggestion or None
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.classify import ClassifyResult
from app.ai.rag import RagResult
from app.ai.schemas import (
    AI_PENDING_TIMEOUT_SECONDS,
    AISuggestion,
    Classification,
    KBSource,
    Resolution,
    StatusReason,
    SupportGroupRef,
)
from app.models.ai import AISuggestionRecord
from app.models.core import SupportGroup
from app.taxonomy import AISuggestionStatus

logger = logging.getLogger("app.ai.suggestions")


def start_suggestion(session: Session, ticket_id: int) -> AISuggestionRecord:
    """Add a ``pending`` row (flushed, not committed), filled in later by save_suggestion()."""
    record = AISuggestionRecord(ticket_id=ticket_id, status=AISuggestionStatus.PENDING.value)
    session.add(record)
    session.flush()
    return record


def save_suggestion(
    session: Session,
    ticket_id: int,
    classification: ClassifyResult,
    resolution: RagResult | None = None,
    *,
    record: AISuggestionRecord | None = None,
) -> AISuggestionRecord:
    """Store the AI results for a ticket (flushed, not committed).

    Fills ``record`` (a pending row from start_suggestion()) if given, else adds a new row.

    The status comes from the classification, then:
    - no KB answer (RAG ``needs_review``) turns ``ready`` into ``needs_review``
      (``no_relevant_sources``);
    - a failed RAG call keeps the classification, without an answer, so the agent still
      gets the category, priority and group.
    """
    status = classification.status
    reason = classification.status_reason
    group_id = None

    if status != AISuggestionStatus.FAILED:
        group_id = session.scalar(
            select(SupportGroup.id).where(SupportGroup.name == classification.support_group)
        )
        if group_id is None:
            # classify() only returns known groups, so the support_groups table is missing one.
            logger.error("Support group %r is not in the database", classification.support_group)
            status, reason = AISuggestionStatus.FAILED, StatusReason.INVALID_AI_OUTPUT

    has_result = status != AISuggestionStatus.FAILED
    if (
        has_result
        and resolution is not None
        and resolution.status == AISuggestionStatus.NEEDS_REVIEW
        and status == AISuggestionStatus.READY
    ):
        status, reason = AISuggestionStatus.NEEDS_REVIEW, resolution.status_reason
    if resolution is not None and resolution.status == AISuggestionStatus.FAILED:
        logger.warning(
            "Saving the classification without a RAG answer (%s)", resolution.status_reason
        )

    answer = resolution.resolution if has_result and resolution is not None else None
    values = dict(
        status=status.value,
        status_reason=reason.value if reason else None,
        category=classification.category.value if has_result else None,
        priority=classification.priority.value if has_result else None,
        support_group_id=group_id if has_result else None,
        confidence=classification.confidence if has_result else None,
        answer=answer.answer if answer else None,
        sources=[s.model_dump() for s in answer.sources] if answer else [],
        model=_join(classification.model, resolution.model if resolution else None),
        prompt_version=_join(
            classification.prompt_version, resolution.prompt_version if resolution else None
        ),
        input_tokens=classification.input_tokens + (resolution.input_tokens if resolution else 0),
        output_tokens=classification.output_tokens
        + (resolution.output_tokens if resolution else 0),
        latency_ms=classification.latency_ms + (resolution.latency_ms if resolution else 0.0),
    )
    if record is None:
        record = AISuggestionRecord(ticket_id=ticket_id, **values)
        session.add(record)
    else:
        for name, value in values.items():
            setattr(record, name, value)
    session.flush()
    return record


def latest_suggestion(
    session: Session, ticket_id: int, *, now: datetime | None = None
) -> AISuggestion | None:
    """The newest suggestion for a ticket, or None if the AI hasn't been asked about it."""
    row = session.execute(
        select(AISuggestionRecord, SupportGroup.name)
        .outerjoin(SupportGroup, SupportGroup.id == AISuggestionRecord.support_group_id)
        .where(AISuggestionRecord.ticket_id == ticket_id)
        .order_by(AISuggestionRecord.created_at.desc(), AISuggestionRecord.id.desc())
        .limit(1)
    ).first()
    if row is None:
        return None
    return to_contract(row[0], row[1], now=now)


def to_contract(
    record: AISuggestionRecord, group_name: str | None, *, now: datetime | None = None
) -> AISuggestion:
    """A stored row in the API contract's shape (docs/ai-api.md).

    A row still ``pending`` after AI_PENDING_TIMEOUT_SECONDS is shown as failed
    (``timed_out``), so the AI panel never waits forever.
    """
    now = now or datetime.now(UTC)
    status = AISuggestionStatus(record.status)
    reason = StatusReason(record.status_reason) if record.status_reason else None
    if status == AISuggestionStatus.PENDING and now - record.created_at > timedelta(
        seconds=AI_PENDING_TIMEOUT_SECONDS
    ):
        status, reason = AISuggestionStatus.FAILED, StatusReason.TIMED_OUT

    has_result = status in (AISuggestionStatus.READY, AISuggestionStatus.NEEDS_REVIEW)
    classification = None
    if has_result:
        classification = Classification(
            category=record.category,
            priority=record.priority,
            support_group=SupportGroupRef(id=record.support_group_id, name=group_name),
            confidence=record.confidence,
        )
    resolution = None
    if has_result and record.answer is not None:
        resolution = Resolution(
            answer=record.answer, sources=[KBSource(**s) for s in record.sources]
        )

    return AISuggestion(
        id=record.id,
        ticket_id=record.ticket_id,
        status=status,
        status_reason=reason,
        classification=classification,
        resolution=resolution,
        model=record.model,
        prompt_version=record.prompt_version,
        created_at=record.created_at,
        decision=record.decision if has_result else None,
        decided_by=record.decided_by if has_result else None,
        decided_at=record.decided_at if has_result else None,
    )


def _join(first: str | None, second: str | None) -> str | None:
    """'a+b' when both are set and differ, e.g. prompt versions 'classify_v1+rag_v1'."""
    parts = [p for p in (first, second) if p]
    return "+".join(dict.fromkeys(parts)) or None
