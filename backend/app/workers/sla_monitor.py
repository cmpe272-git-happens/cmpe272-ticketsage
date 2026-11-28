"""SLA monitor that emits one warning and one breach event per ticket.

monitor_slas() checks the resolution target (sla_due_at); monitor_triage() checks the
triage target (triage_due_at, #188) of tickets nobody has triaged yet.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.events import EventType
from app.events.publisher import publish
from app.models.ai import AISuggestionRecord
from app.models.core import Ticket, User
from app.services.sla import is_triaged
from app.services.tickets import audit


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


def _triage_recipients(db: Session, ticket: Ticket) -> list[int]:
    """Agents of the group the AI suggested, or every agent if it suggested none."""
    group_id = db.scalar(
        select(AISuggestionRecord.support_group_id)
        .where(AISuggestionRecord.ticket_id == ticket.id)
        .order_by(AISuggestionRecord.created_at.desc(), AISuggestionRecord.id.desc())
        .limit(1)
    )
    query = select(User.id).where(User.role == "agent").order_by(User.id)
    if group_id is not None:
        in_group = list(db.scalars(query.where(User.group_id == group_id)))
        if in_group:
            return in_group
    return list(db.scalars(query))


def monitor_triage(db: Session, now: datetime | None = None) -> tuple[int, int]:
    """Warn and breach tickets nobody has triaged by their triage due time (#188).

    One warning at 80% of the window and one breach per ticket, like monitor_slas(). A
    ticket stops counting once it is triaged (app.services.sla.is_triaged). Returns
    ``(warnings, breaches)``.
    """
    current = now or datetime.now(UTC)
    warnings = breaches = 0
    query = select(Ticket).where(
        Ticket.triage_due_at.is_not(None),
        Ticket.triage_breached.is_(False),
        Ticket.status.not_in(("resolved", "closed")),
    )
    for ticket in db.scalars(query):
        if is_triaged(ticket) or ticket.created_at is None:
            continue
        created_at = ticket.created_at
        due_at = ticket.triage_due_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        if due_at.tzinfo is None:
            due_at = due_at.replace(tzinfo=UTC)
        total_seconds = (due_at - created_at).total_seconds()
        elapsed_seconds = (current - created_at).total_seconds()
        data = {"kind": "triage", "due_at": due_at.isoformat()}
        if total_seconds <= 0 or elapsed_seconds >= total_seconds:
            data["minutes_overdue"] = max(0, round((current - due_at).total_seconds() / 60))
            data["notify_user_ids"] = _triage_recipients(db, ticket)
            publish(EventType.SLA_BREACHED, {"ticket_id": ticket.id, "data": data})
            audit(db, None, "ticket.triage_breached", ticket.id, {"due_at": due_at.isoformat()})
            ticket.triage_breached = True
            ticket.triage_warning_sent = True
            breaches += 1
        elif elapsed_seconds >= total_seconds * 0.8 and not ticket.triage_warning_sent:
            data["minutes_remaining"] = max(1, round((due_at - current).total_seconds() / 60))
            data["notify_user_ids"] = _triage_recipients(db, ticket)
            publish(EventType.SLA_WARNING, {"ticket_id": ticket.id, "data": data})
            ticket.triage_warning_sent = True
            warnings += 1
    db.commit()
    return warnings, breaches
