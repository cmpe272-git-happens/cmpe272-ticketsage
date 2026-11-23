"""SLA monitor that emits one warning and one breach event per ticket."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.events import EventType
from app.events.publisher import publish
from app.models.core import Ticket


def monitor_slas(db: Session, now: datetime | None = None) -> tuple[int, int]:
    """Publish SLA warning/breach events and return ``(warnings, breaches)``."""
    current = now or datetime.now(UTC)
    warnings = breaches = 0
    query = select(Ticket).where(
        Ticket.sla_due_at.is_not(None),
        Ticket.status.not_in(("resolved", "closed")),
    )
    for ticket in db.scalars(query):
        due_at = ticket.sla_due_at
        if due_at is None:
            continue
        created_at = ticket.created_at
        if created_at is None:
            continue
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        if due_at.tzinfo is None:
            due_at = due_at.replace(tzinfo=UTC)
        total_seconds = (due_at - created_at).total_seconds()
        elapsed_seconds = (current - created_at).total_seconds()
        if total_seconds <= 0 or elapsed_seconds >= total_seconds:
            if not ticket.sla_breached:
                publish(
                    EventType.SLA_BREACHED,
                    {"ticket_id": ticket.id, "data": {"due_at": due_at.isoformat()}},
                )
                ticket.sla_breached = True
                ticket.sla_warning_sent = True
                breaches += 1
        elif elapsed_seconds >= total_seconds * 0.8 and not ticket.sla_warning_sent:
            publish(
                EventType.SLA_WARNING,
                {"ticket_id": ticket.id, "data": {"due_at": due_at.isoformat()}},
            )
            ticket.sla_warning_sent = True
            warnings += 1
    db.commit()
    return warnings, breaches
