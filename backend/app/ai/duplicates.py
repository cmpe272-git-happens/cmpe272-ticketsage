"""Duplicate ticket detection with vector similarity (#70).

    embed_ticket(session, ticket_id, masked_text, embedder)      # the AI worker, per ticket
    find_similar(session, masked_text, embedder, viewer=user)    # while typing a new ticket
    find_similar_to_ticket(session, ticket_id, viewer=agent)     # on a ticket's page

Uses the KB's embedding model (local MiniLM), so it costs no LLM calls. Suggestions only:
tickets are never merged or closed automatically; a person decides.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.kb.embeddings import Embedder
from app.models.ai import TicketEmbedding
from app.models.core import Ticket, User
from app.pii import MaskedText

# Lowest cosine similarity to count as a likely duplicate. Measured on
# docs/eval/duplicate_pairs.json (MiniLM, 2026-11-27): 0.60 catches 8 of 10 duplicate pairs
# with 0 of 10 false alarms (0.55 would catch all 10 but warn wrongly twice). A missed
# duplicate only means no warning, a wrong one annoys people, so the stricter value wins.
MIN_SIMILARITY = 0.60
MAX_RESULTS = 5
# Only recent tickets: an old one with the same problem is history, not a duplicate.
WINDOW = timedelta(days=30)
CLOSED_STATUSES = ("resolved", "closed")
STAFF_ROLES = ("agent", "admin")


@dataclass(frozen=True)
class SimilarTicket:
    id: int
    number: str
    title: str
    status: str
    created_at: datetime
    score: float


def ticket_text(masked: MaskedText) -> str:
    """The text that is embedded: the masked ticket without the <ticket> labels."""
    lines = [
        line.removeprefix("Title: ")
        for line in masked.text.splitlines()
        if line not in ("<ticket>", "</ticket>", "Description:") and not line.startswith("Type: ")
    ]
    return "\n".join(lines).strip()


def embed_ticket(session: Session, ticket_id: int, masked: MaskedText, embedder: Embedder) -> None:
    """Save (or replace) a ticket's embedding. Flushed, not committed."""
    [vector] = embedder.embed([ticket_text(masked)])
    model = getattr(embedder, "model_id", "unknown")
    session.execute(
        insert(TicketEmbedding)
        .values(ticket_id=ticket_id, embedding=vector, embedding_model=model)
        .on_conflict_do_update(
            index_elements=[TicketEmbedding.ticket_id],
            set_={"embedding": vector, "embedding_model": model},
        )
    )
    session.flush()


def _search(
    session: Session,
    vector: list[float],
    *,
    viewer: User,
    exclude_ticket_id: int | None = None,
    now: datetime | None = None,
) -> list[SimilarTicket]:
    now = now or datetime.now(UTC)
    distance = TicketEmbedding.embedding.cosine_distance(vector).label("distance")
    query = (
        select(Ticket.id, Ticket.number, Ticket.title, Ticket.status, Ticket.created_at, distance)
        .join(TicketEmbedding, TicketEmbedding.ticket_id == Ticket.id)
        .where(
            Ticket.status.not_in(CLOSED_STATUSES),
            Ticket.created_at >= now - WINDOW,
            distance <= 1 - MIN_SIMILARITY,
        )
        .order_by(distance)
        .limit(MAX_RESULTS)
    )
    if exclude_ticket_id is not None:
        query = query.where(Ticket.id != exclude_ticket_id)
    # Employees may only see their own tickets ("you already reported this").
    if viewer.role not in STAFF_ROLES:
        query = query.where(Ticket.requester_id == viewer.id)
    return [
        SimilarTicket(r.id, r.number, r.title, r.status, r.created_at, round(1 - r.distance, 4))
        for r in session.execute(query)
    ]


def find_similar(
    session: Session,
    masked: MaskedText,
    embedder: Embedder,
    *,
    viewer: User,
    now: datetime | None = None,
) -> list[SimilarTicket]:
    """Recent open tickets that look like the same problem, best match first."""
    [vector] = embedder.embed([ticket_text(masked)])
    return _search(session, vector, viewer=viewer, now=now)


def find_similar_to_ticket(
    session: Session, ticket_id: int, *, viewer: User, now: datetime | None = None
) -> list[SimilarTicket] | None:
    """Likely duplicates of an existing ticket; None if it has no embedding yet."""
    vector = session.scalar(
        select(TicketEmbedding.embedding).where(TicketEmbedding.ticket_id == ticket_id)
    )
    if vector is None:
        return None
    return _search(session, list(vector), viewer=viewer, exclude_ticket_id=ticket_id, now=now)


def embed_missing(session: Session, embedder: Embedder, masked_ticket) -> int:
    """Embed open tickets that have no embedding yet (e.g. created before #70). No LLM."""
    ids = list(
        session.scalars(
            select(Ticket.id).where(
                Ticket.status.not_in(CLOSED_STATUSES),
                ~select(TicketEmbedding.ticket_id)
                .where(TicketEmbedding.ticket_id == Ticket.id)
                .exists(),
            )
        )
    )
    for ticket_id in ids:
        embed_ticket(
            session, ticket_id, masked_ticket(session, session.get(Ticket, ticket_id)), embedder
        )
    session.commit()
    return len(ids)
