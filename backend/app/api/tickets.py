from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.suggestions import start_suggestion
from app.api.schemas import (
    ApprovalRequest,
    CommentCreate,
    CommentResponse,
    GroupResponse,
    StatsResponse,
    TicketCreate,
    TicketResponse,
    TicketUpdate,
    TriageHint,
    WorkflowStatusResponse,
)
from app.db import get_db
from app.events import EventType
from app.events.publisher import PublishError, publish
from app.metrics import TICKETS_CREATED
from app.models.ai import AISuggestionRecord, SelfServiceEvent
from app.models.core import SLAPolicy, SupportGroup, Ticket, TicketComment, User
from app.security import current_user, require_roles
from app.services.sla import is_triaged, set_resolution_due, set_triage_due
from app.services.tickets import audit, can_change_status, change_status
from app.workflows.camunda import CamundaUnavailable, complete_approval, start_approval

router = APIRouter(prefix="/tickets", tags=["tickets"])


def emit(event_type: EventType, ticket: Ticket, actor_id: int, data: dict | None = None) -> None:
    try:
        publish(event_type, {"ticket_id": ticket.id, "actor_id": actor_id, "data": data or {}})
    except PublishError:
        # Persistence is the source of truth; an unavailable queue must not make the API unusable.
        pass


def assignment_data(db: Session, ticket: Ticket, previous_assignee_id: int | None) -> dict:
    """`TicketAssigned` data as docs/events.md defines it, with the group's name for messages."""
    group = db.get(SupportGroup, ticket.group_id) if ticket.group_id else None
    return {
        "assignee_id": ticket.assignee_id,
        "group_id": ticket.group_id,
        "support_group": group.name if group else None,
        "previous_assignee_id": previous_assignee_id,
    }


def _status_value(value: object) -> str | None:
    return getattr(value, "value", value)


def can_view(ticket: Ticket, user: User) -> bool:
    return user.role in {"agent", "admin"} or ticket.requester_id == user.id


@router.post("", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def create_ticket(
    request: TicketCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
) -> Ticket:
    policy = (
        db.scalar(select(SLAPolicy).where(SLAPolicy.priority == request.priority))
        if request.priority
        else None
    )
    due_at = datetime.now(UTC) + timedelta(minutes=policy.resolution_minutes) if policy else None
    ticket = Ticket(
        number="PENDING",
        type=request.type,
        title=request.title.strip(),
        description=request.description.strip(),
        category=request.category,
        priority=request.priority,
        requester_id=user.id,
        sla_due_at=due_at,
    )
    db.add(ticket)
    db.flush()
    ticket.number = f"{'INC' if ticket.type == 'incident' else 'REQ'}-{1000 + ticket.id}"
    # Triage target from creation (#188): the default priority until the AI suggests one.
    set_triage_due(db, ticket)
    audit(db, user.id, "ticket.created", ticket.id, {"number": ticket.number})
    # Saved with the ticket, so the agent's AI panel shows "AI is analysing" at once and
    # keeps polling until the AI worker (app.workers.ai) fills it in.
    start_suggestion(db, ticket.id)
    if ticket.type == "request":
        ticket.workflow_started_at = datetime.now(UTC)
        try:
            ticket.workflow_instance_id = start_approval(ticket.id, ticket.number)
            ticket.workflow_status = "awaiting_approval"
        except CamundaUnavailable:
            ticket.workflow_status = "fallback_pending"
        audit(db, None, "workflow.started", ticket.id, {"status": ticket.workflow_status})
    db.commit()
    db.refresh(ticket)
    TICKETS_CREATED.labels(ticket.type).inc()
    emit(
        EventType.TICKET_CREATED,
        ticket,
        user.id,
        {"title": ticket.title, "type": ticket.type, "number": ticket.number},
    )
    return ticket


@router.post("/{ticket_id}/approval", response_model=TicketResponse)
def approve_ticket(
    ticket_id: int,
    request: ApprovalRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles("admin"))],
) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or ticket.type != "request":
        raise HTTPException(status_code=404, detail="Service request not found")
    approved = request.decision == "approve"
    if ticket.workflow_instance_id and ticket.workflow_status == "awaiting_approval":
        try:
            complete_approval(ticket.workflow_instance_id, approved, request.note)
        except CamundaUnavailable as exc:
            raise HTTPException(
                status_code=503, detail="Camunda approval service unavailable"
            ) from exc
    ticket.workflow_status = "approved" if approved else "rejected"
    audit(
        db,
        user.id,
        "workflow.approved" if approved else "workflow.rejected",
        ticket.id,
        {"note": request.note},
    )
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/{ticket_id}/workflow", response_model=WorkflowStatusResponse)
def workflow_status(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
) -> WorkflowStatusResponse:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or not can_view(ticket, user):
        raise HTTPException(status_code=404, detail="Ticket not found")
    return WorkflowStatusResponse(
        ticket_id=ticket.id,
        status=ticket.workflow_status,
        instance_id=ticket.workflow_instance_id,
        started_at=ticket.workflow_started_at,
    )


@router.get("/groups", response_model=list[GroupResponse])
def list_groups(
    db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(current_user)]
) -> list[SupportGroup]:
    return list(db.scalars(select(SupportGroup).order_by(SupportGroup.name)))


@router.get("", response_model=list[TicketResponse])
def list_tickets(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
    mine: Annotated[bool, Query()] = False,
) -> list[Ticket]:
    query = select(Ticket).order_by(Ticket.created_at.desc(), Ticket.id.desc())
    if mine or user.role == "employee":
        query = query.where(Ticket.requester_id == user.id)
    return list(db.scalars(query))


@router.get("/queues/{group_id}", response_model=list[TicketResponse])
def queue(
    group_id: int,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(require_roles("agent", "admin"))],
) -> list[Ticket]:
    return list(
        db.scalars(
            select(Ticket)
            .where(Ticket.group_id == group_id, Ticket.status.not_in(("closed", "resolved")))
            .order_by(Ticket.created_at)
        )
    )


@router.get("/stats", response_model=StatsResponse)
def stats(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(require_roles("admin"))],
) -> StatsResponse:
    status_rows = db.execute(select(Ticket.status, func.count()).group_by(Ticket.status))
    priority_rows = db.execute(
        select(Ticket.priority, func.count())
        .where(Ticket.priority.is_not(None))
        .group_by(Ticket.priority)
    )
    breached = (
        db.scalar(select(func.count()).select_from(Ticket).where(Ticket.sla_breached.is_(True)))
        or 0
    )
    # Agents' decisions on AI suggestions (#185). Only decided suggestions count: pending,
    # failed and not yet decided ones are left out.
    decisions = dict(
        db.execute(
            select(AISuggestionRecord.decision, func.count())
            .where(AISuggestionRecord.decision.is_not(None))
            .group_by(AISuggestionRecord.decision)
        ).all()
    )
    accepted = decisions.get("accepted", 0)
    decided = accepted + decisions.get("overridden", 0)
    # Self-service (#186): answers shown on the New ticket form, and "That fixed it" clicks.
    self_service = dict(
        db.execute(
            select(SelfServiceEvent.kind, func.count()).group_by(SelfServiceEvent.kind)
        ).all()
    )
    shown = self_service.get("shown", 0)
    solved = self_service.get("solved", 0)
    return StatsResponse(
        by_status={str(key): count for key, count in status_rows},
        by_priority={str(key): count for key, count in priority_rows},
        sla_breaches=breached,
        ai_acceptance_rate=accepted / decided if decided else 0.0,
        ai_decisions=decided,
        self_service_shown=shown,
        self_service_solved=solved,
        deflection_rate=min(1.0, solved / shown) if shown else 0.0,
    )


@router.get("/triage-hints", response_model=list[TriageHint])
def triage_hints(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(require_roles("agent", "admin"))],
) -> list[TriageHint]:
    """Open tickets nobody has triaged yet: triage due time and the AI's suggestion (#188).

    A suggestion only: the ticket's own priority, category and group stay unset until an
    agent accepts, overrides or triages it.
    """
    tickets = [
        t
        for t in db.scalars(
            select(Ticket).where(Ticket.status == "new", Ticket.assignee_id.is_(None))
        )
        if not is_triaged(t)
    ]
    if not tickets:
        return []
    # The latest finished suggestion per ticket.
    latest: dict[int, AISuggestionRecord] = {}
    for record in db.scalars(
        select(AISuggestionRecord)
        .where(
            AISuggestionRecord.ticket_id.in_([t.id for t in tickets]),
            AISuggestionRecord.status.in_(("ready", "needs_review")),
        )
        .order_by(AISuggestionRecord.created_at, AISuggestionRecord.id)
    ):
        latest[record.ticket_id] = record
    hints = []
    for ticket in tickets:
        record = latest.get(ticket.id)
        hints.append(
            TriageHint(
                ticket_id=ticket.id,
                triage_due_at=ticket.triage_due_at,
                triage_breached=ticket.triage_breached,
                ai_category=record.category if record else None,
                ai_priority=record.priority if record else None,
                ai_support_group_id=record.support_group_id if record else None,
            )
        )
    return sorted(hints, key=lambda h: (h.triage_due_at is None, h.triage_due_at or 0))


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or not can_view(ticket, user):
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


def _check_assignment(db: Session, user: User, changes: dict) -> None:
    """Who may assign, and to whom (#210). Runs before anything changes. `null` unassigns."""
    if "assignee_id" not in changes and "group_id" not in changes:
        return
    if user.role not in {"agent", "admin"}:
        raise HTTPException(status_code=403, detail="Only agents can assign tickets")
    assignee_id = changes.get("assignee_id")
    if assignee_id is not None:
        assignee = db.get(User, assignee_id)
        if assignee is None or assignee.role not in {"agent", "admin"}:
            raise HTTPException(status_code=422, detail="Assignee must be a support agent or admin")
    group_id = changes.get("group_id")
    if group_id is not None and db.get(SupportGroup, group_id) is None:
        raise HTTPException(status_code=422, detail="Support group not found")


@router.patch("/{ticket_id}", response_model=TicketResponse)
def update_ticket(
    ticket_id: int,
    request: TicketUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or not can_view(ticket, user):
        raise HTTPException(status_code=404, detail="Ticket not found")
    if user.role == "employee" and ticket.requester_id != user.id:
        raise HTTPException(status_code=403, detail="Insufficient role")
    changes = request.model_dump(exclude_unset=True)
    _check_assignment(db, user, changes)
    previous_assignee_id, previous_group_id = ticket.assignee_id, ticket.group_id
    from_status = _status_value(ticket.status)
    # Triage is the support team's job (#213): a requester may only edit the title and text.
    if user.role not in {"agent", "admin"} and {"category", "priority"} & changes.keys():
        raise HTTPException(status_code=403, detail="Only agents can triage tickets")
    if "status" in changes and changes["status"] is not None:
        if not can_change_status(user.role):
            raise HTTPException(status_code=403, detail="Only agents can change ticket status")
        change_status(db, ticket, changes.pop("status"), user.id)
    if "assignee_id" in changes or "group_id" in changes:
        if "assignee_id" in changes:
            ticket.assignee_id = changes.pop("assignee_id")
        if "group_id" in changes:
            ticket.group_id = changes.pop("group_id")
        audit(
            db,
            user.id,
            "ticket.assigned",
            ticket.id,
            {"assignee_id": ticket.assignee_id, "group_id": ticket.group_id},
        )
    for field, value in changes.items():
        setattr(ticket, field, value)
    if changes.get("priority") is not None:
        # "Save triage": the resolution target counts from creation, like Accept and
        # Override (#188), so time waiting in the queue counts.
        set_resolution_due(db, ticket)
    audit(
        db,
        user.id,
        "ticket.updated",
        ticket.id,
        {"fields": list(request.model_dump(exclude_unset=True))},
    )
    db.commit()
    db.refresh(ticket)
    # Only when the assignee or group really changed (#199): every status change on a routed
    # ticket used to send the requester another "was assigned".
    if (ticket.assignee_id, ticket.group_id) != (previous_assignee_id, previous_group_id):
        emit(
            EventType.TICKET_ASSIGNED,
            ticket,
            user.id,
            assignment_data(db, ticket, previous_assignee_id),
        )
    if request.status:
        to_status = request.status.value
        event = (
            EventType.TICKET_CLOSED
            if to_status == "closed"
            else EventType.TICKET_RESOLVED
            if to_status == "resolved"
            else EventType.TICKET_STATUS_CHANGED
        )
        emit(event, ticket, user.id, {"from_status": from_status, "to_status": to_status})
    return ticket


@router.post(
    "/{ticket_id}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED
)
def add_comment(
    ticket_id: int,
    request: CommentCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
) -> TicketComment:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or not can_view(ticket, user):
        raise HTTPException(status_code=404, detail="Ticket not found")
    comment = TicketComment(
        ticket_id=ticket_id,
        author_id=user.id,
        body=request.body.strip(),
        # Internal notes are for staff (#211); an employee's comment is always public.
        is_internal=request.is_internal and user.role in {"agent", "admin"},
    )
    db.add(comment)
    db.flush()  # gives the comment its id for the audit entry
    audit(db, user.id, "ticket.comment_added", ticket_id, {"comment_id": comment.id})
    db.commit()
    db.refresh(comment)
    # `internal` keeps the requester from being notified of an internal note (#212).
    emit(
        EventType.COMMENT_ADDED,
        ticket,
        user.id,
        {"comment_id": comment.id, "author_id": user.id, "internal": comment.is_internal},
    )
    return comment


@router.get("/{ticket_id}/comments", response_model=list[CommentResponse])
def list_comments(
    ticket_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(current_user)],
) -> list[TicketComment]:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or not can_view(ticket, user):
        raise HTTPException(status_code=404, detail="Ticket not found")
    query = (
        select(TicketComment)
        .where(TicketComment.ticket_id == ticket_id)
        .order_by(TicketComment.created_at)
    )
    if user.role not in {"agent", "admin"}:
        # Internal notes are for staff only (#211), not just hidden by the UI.
        query = query.where(TicketComment.is_internal.is_(False))
    return list(db.scalars(query))


# End of ticket API routes.
