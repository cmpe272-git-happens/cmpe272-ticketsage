"""AI suggestion endpoints for the agent's AI panel (contract: docs/ai-api.md)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.schemas import AISuggestion
from app.ai.suggestions import latest_suggestion
from app.db import get_db
from app.models.core import Ticket, User
from app.security import require_roles

router = APIRouter(prefix="/tickets", tags=["ai"])


@router.get("/{ticket_id}/ai-suggestion", response_model=AISuggestion)
def get_ai_suggestion(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(require_roles("agent", "admin"))],
) -> AISuggestion:
    """The latest AI suggestion for a ticket. 404 if the ticket or a suggestion doesn't exist."""
    if db.get(Ticket, ticket_id) is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    suggestion = latest_suggestion(db, ticket_id)
    if suggestion is None:
        raise HTTPException(status_code=404, detail="No AI suggestion for this ticket")
    return suggestion
