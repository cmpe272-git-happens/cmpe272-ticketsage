"""Thumbs up / down from agents on AI suggestions (#73).

    suggestion = give_feedback(session, ticket_id, suggestion_id, user_id, "up", comment=None)
    session.commit()  # the caller (the API) owns the transaction

Shows how useful the AI is in real use, next to the offline evaluation (docs/eval/).
"""

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ai.schemas import AISuggestion, FeedbackRating, FeedbackSummary
from app.ai.suggestions import to_contract
from app.models.ai import AIFeedbackRecord, AISuggestionRecord
from app.models.core import SupportGroup, Ticket
from app.pii import mask_secrets
from app.services.tickets import audit
from app.taxonomy import AISuggestionStatus

WITH_RESULTS = (AISuggestionStatus.READY, AISuggestionStatus.NEEDS_REVIEW)


class FeedbackError(Exception):
    """A request the rules don't allow. ``status_code`` is the HTTP status to return."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def feedback_summary(
    session: Session, suggestion_id: int, viewer_id: int | None
) -> FeedbackSummary:
    """Up and down counts for a suggestion, and the viewer's own vote."""
    counts = dict(
        session.execute(
            select(AIFeedbackRecord.rating, func.count())
            .where(AIFeedbackRecord.suggestion_id == suggestion_id)
            .group_by(AIFeedbackRecord.rating)
        ).all()
    )
    mine = None
    if viewer_id is not None:
        mine = session.scalar(
            select(AIFeedbackRecord.rating).where(
                AIFeedbackRecord.suggestion_id == suggestion_id,
                AIFeedbackRecord.user_id == viewer_id,
            )
        )
    return FeedbackSummary(
        up=counts.get("up", 0),
        down=counts.get("down", 0),
        mine=FeedbackRating(mine) if mine else None,
    )


def with_feedback(session: Session, suggestion: AISuggestion, viewer_id: int) -> AISuggestion:
    """The suggestion with its feedback filled in (only when it has results)."""
    if suggestion.status not in WITH_RESULTS:
        return suggestion
    return suggestion.model_copy(
        update={"feedback": feedback_summary(session, suggestion.id, viewer_id)}
    )


def give_feedback(
    session: Session,
    ticket_id: int,
    suggestion_id: int,
    user_id: int,
    rating: FeedbackRating,
    comment: str | None = None,
) -> AISuggestion:
    """Save (or change) the user's vote and audit it. Returns the suggestion with its feedback.

    Raises:
        FeedbackError: 404 no ticket; 409 the suggestion isn't this ticket's, or is pending
            or failed (there's nothing to rate).
    """
    if session.get(Ticket, ticket_id) is None:
        raise FeedbackError(404, "Ticket not found")
    record = session.scalar(
        select(AISuggestionRecord).where(
            AISuggestionRecord.id == suggestion_id, AISuggestionRecord.ticket_id == ticket_id
        )
    )
    if record is None:
        raise FeedbackError(409, "This AI suggestion doesn't belong to the ticket")
    group = session.scalar(
        select(SupportGroup.name).where(SupportGroup.id == record.support_group_id)
    )
    suggestion = to_contract(record, group)
    if suggestion.status not in WITH_RESULTS:
        raise FeedbackError(409, f"An AI suggestion that is {suggestion.status} can't be rated")

    previous = session.scalar(
        select(AIFeedbackRecord.rating).where(
            AIFeedbackRecord.suggestion_id == suggestion_id, AIFeedbackRecord.user_id == user_id
        )
    )
    # A comment can contain a pasted password or card number: never store those.
    clean_comment = mask_secrets(comment.strip()).text if comment and comment.strip() else None
    session.execute(
        insert(AIFeedbackRecord)
        .values(
            suggestion_id=suggestion_id,
            user_id=user_id,
            rating=rating.value,
            comment=clean_comment,
        )
        .on_conflict_do_update(
            constraint="uq_ai_feedback_suggestion_user",
            set_={"rating": rating.value, "comment": clean_comment, "updated_at": func.now()},
        )
    )
    audit(
        session,
        user_id,
        "ai_suggestion.feedback",
        ticket_id,
        {
            "suggestion_id": suggestion_id,
            "rating": rating.value,
            "previous": previous,
            "comment": clean_comment,
            "model": record.model,
            "prompt_version": record.prompt_version,
        },
    )
    session.flush()
    return with_feedback(session, suggestion, user_id)
