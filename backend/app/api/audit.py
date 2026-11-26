"""Audit log for admins (#71): who did what to which ticket, and when.

Entries with no actor were written by the system: the AI worker's suggestions
(``ai_suggestion.created``) and SLA breaches. Every other entry names the person, so the
log can be filtered to "AI and system" or "people" as well as by ticket and by person.
"""

import json
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.api.schemas import UserResponse
from app.db import get_db
from app.models.core import AuditLog, Ticket, User
from app.security import require_roles

router = APIRouter(prefix="/audit", tags=["audit"])

AdminOnly = Annotated[User, Depends(require_roles("admin"))]


class AuditEntryResponse(BaseModel):
    id: int
    created_at: datetime
    action: str
    actor_id: int | None
    actor_name: str | None
    actor_role: str | None
    entity_type: str
    entity_id: int
    ticket_number: str | None
    details: dict[str, Any]


class AuditPage(BaseModel):
    items: list[AuditEntryResponse]
    total: int


def _details(raw: str | None) -> dict[str, Any]:
    try:
        value = json.loads(raw or "{}")
    except ValueError:
        return {"raw": raw}
    return value if isinstance(value, dict) else {"value": value}


@router.get("", response_model=AuditPage)
def list_audit(
    db: Annotated[Session, Depends(get_db)],
    _: AdminOnly,
    ticket_number: Annotated[str | None, Query(max_length=32)] = None,
    actor_id: int | None = None,
    actor_type: Literal["human", "system"] | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AuditPage:
    """Newest first. ``actor_type=system`` is entries with no person (AI and SLA)."""
    filters = []
    if ticket_number and ticket_number.strip():
        filters.append(func.upper(Ticket.number) == ticket_number.strip().upper())
    if actor_id is not None:
        filters.append(AuditLog.actor_id == actor_id)
    if actor_type == "human":
        filters.append(AuditLog.actor_id.is_not(None))
    elif actor_type == "system":
        filters.append(AuditLog.actor_id.is_(None))

    query = (
        select(AuditLog, User, Ticket)
        .outerjoin(User, User.id == AuditLog.actor_id)
        .outerjoin(Ticket, and_(AuditLog.entity_type == "ticket", Ticket.id == AuditLog.entity_id))
        .where(*filters)
    )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.execute(
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).offset(offset)
    ).all()
    return AuditPage(
        total=total,
        items=[
            AuditEntryResponse(
                id=entry.id,
                created_at=entry.created_at,
                action=entry.action,
                actor_id=entry.actor_id,
                actor_name=actor.name if actor else None,
                actor_role=actor.role if actor else None,
                entity_type=entry.entity_type,
                entity_id=entry.entity_id,
                ticket_number=ticket.number if ticket else None,
                details=_details(entry.details),
            )
            for entry, actor, ticket in rows
        ],
    )


@router.get("/actors", response_model=list[UserResponse])
def list_actors(db: Annotated[Session, Depends(get_db)], _: AdminOnly) -> list[User]:
    """People who appear in the audit log, for the viewer's "person" filter."""
    actor_ids = select(AuditLog.actor_id).where(AuditLog.actor_id.is_not(None)).distinct()
    return list(db.scalars(select(User).where(User.id.in_(actor_ids)).order_by(User.name)))
