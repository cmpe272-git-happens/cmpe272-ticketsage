"""SLA due times (#188): a triage (response) target from creation, and the resolution target.

Both count from when the ticket was created, so time waiting in the queue counts, as in
standard ITSM. The times come from sla_policies (KB-0020): response_minutes for triage,
resolution_minutes once the ticket has a priority.

The AI's suggested priority only sets the triage deadline. It never sets the ticket's
priority, category or group; only an agent's Accept, Override or triage does.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import SLAPolicy, Ticket

# Used for the triage target while the AI is pending, or when it suggested no priority.
DEFAULT_TRIAGE_PRIORITY = "medium"


def is_triaged(ticket: Ticket) -> bool:
    """An agent has taken it, started work, or set its category, priority and group."""
    return (
        ticket.assignee_id is not None
        or ticket.status != "new"
        or bool(ticket.category and ticket.priority and ticket.group_id is not None)
    )


def _created(ticket: Ticket) -> datetime:
    created = ticket.created_at or datetime.now(UTC)
    return created if created.tzinfo else created.replace(tzinfo=UTC)


def set_triage_due(session: Session, ticket: Ticket, priority: str | None = None) -> None:
    """Triage due = created + response time of ``priority`` (default: medium).

    Does nothing once the ticket is triaged: the clock has stopped.
    """
    if is_triaged(ticket):
        return
    minutes = session.scalar(
        select(SLAPolicy.response_minutes).where(
            SLAPolicy.priority == (priority or DEFAULT_TRIAGE_PRIORITY)
        )
    )
    if minutes is not None:
        ticket.triage_due_at = _created(ticket) + timedelta(minutes=minutes)


def set_resolution_due(session: Session, ticket: Ticket) -> None:
    """Resolution due = created + resolution time of the ticket's priority."""
    if ticket.priority is None:
        return
    minutes = session.scalar(
        select(SLAPolicy.resolution_minutes).where(SLAPolicy.priority == ticket.priority)
    )
    if minutes is not None:
        ticket.sla_due_at = _created(ticket) + timedelta(minutes=minutes)
