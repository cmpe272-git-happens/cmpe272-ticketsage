"""AI suggestion endpoints for the agent's AI panel (contract: docs/ai-api.md)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.decisions import DecisionError, DecisionOutcome, decide
from app.ai.feedback import FeedbackError, give_feedback, with_feedback
from app.ai.schemas import AcceptRequest, AISuggestion, FeedbackRequest, OverrideRequest
from app.ai.suggestions import latest_suggestion
from app.api.tickets import assignment_data, emit
from app.db import get_db
from app.events import EventType
from app.models.core import Ticket, User
from app.security import require_roles

router = APIRouter(prefix="/tickets", tags=["ai"])


@router.get("/{ticket_id}/ai-suggestion", response_model=AISuggestion)
def get_ai_suggestion(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles("agent", "admin"))],
) -> AISuggestion:
    """The latest AI suggestion for a ticket. 404 if the ticket or a suggestion doesn't exist."""
    if db.get(Ticket, ticket_id) is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    suggestion = latest_suggestion(db, ticket_id)
    if suggestion is None:
        raise HTTPException(status_code=404, detail="No AI suggestion for this ticket")
    return with_feedback(db, suggestion, user.id)


@router.post("/{ticket_id}/ai-suggestion/feedback", response_model=AISuggestion)
def ai_suggestion_feedback(
    ticket_id: int,
    request: FeedbackRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles("agent", "admin"))],
) -> AISuggestion:
    """Thumbs up or down on a suggestion. Voting again changes the vote."""
    try:
        suggestion = give_feedback(
            db, ticket_id, request.suggestion_id, user.id, request.rating, request.comment
        )
    except FeedbackError as exc:
        db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    db.commit()
    return suggestion


@router.post("/{ticket_id}/ai-suggestion/accept", response_model=AISuggestion)
def accept_ai_suggestion(
    ticket_id: int,
    request: AcceptRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles("agent", "admin"))],
) -> AISuggestion:
    """Apply the AI's category, priority and group to the ticket."""
    return _decide(db, ticket_id, request.suggestion_id, user, None)


@router.post("/{ticket_id}/ai-suggestion/override", response_model=AISuggestion)
def override_ai_suggestion(
    ticket_id: int,
    request: OverrideRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles("agent", "admin"))],
) -> AISuggestion:
    """Apply the agent's own values instead; the suggestion keeps the AI's values."""
    return _decide(db, ticket_id, request.suggestion_id, user, request)


def _decide(
    db: Session,
    ticket_id: int,
    suggestion_id: int,
    user: User,
    override: OverrideRequest | None,
) -> AISuggestion:
    try:
        outcome: DecisionOutcome = decide(db, ticket_id, suggestion_id, user.id, override=override)
    except DecisionError as exc:
        db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    db.commit()
    if outcome.group_changed:
        ticket = db.get(Ticket, ticket_id)
        # Accepting or overriding routes the ticket to a group; the assignee stays the same.
        emit(
            EventType.TICKET_ASSIGNED,
            ticket,
            user.id,
            assignment_data(db, ticket, ticket.assignee_id),
        )
    return with_feedback(db, outcome.suggestion, user.id)
