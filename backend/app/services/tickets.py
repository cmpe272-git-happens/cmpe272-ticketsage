"""Ticket state rules and audit helpers."""

import json
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.core import AuditLog, Ticket, TicketStatusHistory
from app.taxonomy import TicketStatus

ALLOWED_TRANSITIONS = {
    TicketStatus.NEW: {TicketStatus.ASSIGNED, TicketStatus.IN_PROGRESS, TicketStatus.ESCALATED},
    TicketStatus.ASSIGNED: {TicketStatus.IN_PROGRESS, TicketStatus.ESCALATED},
    TicketStatus.IN_PROGRESS: {TicketStatus.RESOLVED, TicketStatus.ESCALATED},
    TicketStatus.RESOLVED: {TicketStatus.CLOSED, TicketStatus.IN_PROGRESS},
    TicketStatus.CLOSED: set(),
    TicketStatus.ESCALATED: {TicketStatus.ASSIGNED, TicketStatus.IN_PROGRESS},
}


def can_change_status(role: str) -> bool:
    """Only support agents and admins may move a ticket through its lifecycle."""
    return role in {"agent", "admin"}


def audit(db: Session, actor_id: int | None, action: str, entity_id: int, details: dict) -> None:
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            entity_type="ticket",
            entity_id=entity_id,
            details=json.dumps(details),
        )
    )


def change_status(db: Session, ticket: Ticket, new_status: TicketStatus, actor_id: int) -> None:
    current = TicketStatus(ticket.status)
    if new_status == current:
        return
    if new_status not in ALLOWED_TRANSITIONS[current]:
        raise HTTPException(
            status_code=409, detail=f"Cannot transition from {current} to {new_status}"
        )
    now = datetime.now(UTC)
    db.add(
        TicketStatusHistory(
            ticket_id=ticket.id, from_status=current, to_status=new_status, changed_by=actor_id
        )
    )
    ticket.status = new_status
    if new_status == TicketStatus.RESOLVED:
        ticket.resolved_at = now
    if new_status == TicketStatus.CLOSED:
        ticket.closed_at = now
    audit(db, actor_id, "ticket.status_changed", ticket.id, {"from": current, "to": new_status})
