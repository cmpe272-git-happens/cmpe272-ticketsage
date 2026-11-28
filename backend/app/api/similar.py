"""Similar open tickets, to warn about duplicates (#70; contract: docs/ai-api.md).

POST /tickets/similar      while a ticket is being typed: "this may already be reported"
GET  /tickets/{id}/similar on a ticket's page: likely duplicates for the agent

Employees only ever see their own tickets; agents and admins see all open tickets.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.ai.classify import build_ticket_text
from app.ai.duplicates import find_similar, find_similar_to_ticket
from app.api.kb import get_embedder
from app.db import get_db
from app.kb.embeddings import Embedder
from app.models.core import Ticket, User
from app.pii import mask_pii
from app.security import current_user

router = APIRouter(prefix="/tickets", tags=["ai"])


class SimilarTicketsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=10000)


class SimilarTicketOut(BaseModel):
    id: int
    number: str
    title: str
    status: str
    created_at: datetime
    score: float = Field(description="Cosine similarity, 0 to 1 (0.60 or more)")


@router.post("/similar", response_model=list[SimilarTicketOut])
def similar_while_typing(
    request: SimilarTicketsRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
) -> list[SimilarTicketOut]:
    """Recent open tickets that look like the same problem. Employees: only their own."""
    text = mask_pii(
        build_ticket_text(request.title, request.description, "incident"),
        names=[user.name] if user.name else [],
        usernames=[user.email.split("@")[0]] if user.email else [],
    )
    return [SimilarTicketOut(**vars(t)) for t in find_similar(db, text, embedder, viewer=user)]


@router.get("/{ticket_id}/similar", response_model=list[SimilarTicketOut])
def similar_to_ticket(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
) -> list[SimilarTicketOut]:
    """Likely duplicates of a ticket. 404 if the ticket doesn't exist or isn't visible."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or (user.role == "employee" and ticket.requester_id != user.id):
        raise HTTPException(status_code=404, detail="Ticket not found")
    found = find_similar_to_ticket(db, ticket_id, viewer=user)
    # No embedding yet (the AI worker hasn't seen it): nothing to compare, not an error.
    return [SimilarTicketOut(**vars(t)) for t in found or []]
