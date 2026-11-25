"""Accept or override an AI suggestion: update the ticket, record the decision, audit it.

    outcome = decide(session, ticket_id, suggestion_id, actor_id)                  # accept
    outcome = decide(session, ticket_id, suggestion_id, actor_id, override=req)    # override
    session.commit()  # the caller (the API) owns the transaction

Rules are in docs/ai-api.md ("Rules for accept and override").
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.schemas import AIDecision, AISuggestion, OverrideRequest
from app.ai.suggestions import latest_suggestion, to_contract
from app.models.ai import AISuggestionRecord
from app.models.core import AuditLog, SLAPolicy, SupportGroup, Ticket
from app.services.tickets import audit
from app.taxonomy import AISuggestionStatus

# Ticket fields the AI suggests. An edit to any of them after the suggestion was made
# means the agent would be accepting advice about an older version of the ticket.
TRIAGE_FIELDS = frozenset({"category", "priority", "group_id"})
DECISION_ACTIONS = tuple(f"ai_suggestion.{d.value}" for d in AIDecision)


class DecisionError(Exception):
    """A request the rules don't allow. ``status_code`` is the HTTP status to return."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class DecisionOutcome:
    suggestion: AISuggestion
    group_changed: bool  # the ticket moved to another support group (send TicketAssigned)


def decide(
    session: Session,
    ticket_id: int,
    suggestion_id: int,
    actor_id: int,
    *,
    override: OverrideRequest | None = None,
    now: datetime | None = None,
) -> DecisionOutcome:
    """Apply the AI's values (accept) or the agent's (override) to the ticket.

    The suggestion keeps the AI's original values either way; the audit log has both.

    Raises:
        DecisionError: 404 no ticket; 409 not the latest suggestion, already decided,
            pending / failed, or the ticket changed since; 422 unknown support group.
    """
    now = now or datetime.now(UTC)
    ticket = session.get(Ticket, ticket_id, with_for_update=True)
    if ticket is None:
        raise DecisionError(404, "Ticket not found")

    # Locked until commit, so two clicks at once can't both record a decision.
    record = session.scalar(
        select(AISuggestionRecord)
        .where(AISuggestionRecord.id == suggestion_id, AISuggestionRecord.ticket_id == ticket_id)
        .with_for_update()
    )
    latest = latest_suggestion(session, ticket_id, now=now)
    if record is None or latest is None or latest.id != record.id:
        raise DecisionError(409, "This is not the ticket's latest AI suggestion")
    if record.decision is not None:
        raise DecisionError(409, "This AI suggestion already has a decision")
    if latest.status not in (AISuggestionStatus.READY, AISuggestionStatus.NEEDS_REVIEW):
        raise DecisionError(409, f"An AI suggestion that is {latest.status} can't be decided")
    if _changed_since(session, ticket_id, record.created_at):
        raise DecisionError(
            409, "The ticket's category, priority or group changed after this suggestion"
        )

    if override is None:
        decision = AIDecision.ACCEPTED
        final = {
            "category": record.category,
            "priority": record.priority,
            "group_id": record.support_group_id,
        }
    else:
        decision = AIDecision.OVERRIDDEN
        if session.get(SupportGroup, override.support_group_id) is None:
            raise DecisionError(422, "Unknown support group")
        final = {
            "category": override.category.value,
            "priority": override.priority.value,
            "group_id": override.support_group_id,
        }

    previous = {
        "category": ticket.category,
        "priority": ticket.priority,
        "group_id": ticket.group_id,
    }
    ticket.category = final["category"]
    ticket.group_id = final["group_id"]
    if final["priority"] != ticket.priority:
        ticket.priority = final["priority"]
        _reset_sla_due(session, ticket)

    record.decision = decision.value
    record.decided_by = actor_id
    record.decided_at = now

    audit(
        session,
        actor_id,
        f"ai_suggestion.{decision.value}",
        ticket.id,
        {
            "suggestion_id": record.id,
            "ai": {
                "category": record.category,
                "priority": record.priority,
                "group_id": record.support_group_id,
                "confidence": record.confidence,
            },
            "applied": final,
            "previous": previous,
            "note": override.note if override else None,
            "model": record.model,
            "prompt_version": record.prompt_version,
        },
    )
    session.flush()

    group_name = session.scalar(
        select(SupportGroup.name).where(SupportGroup.id == record.support_group_id)
    )
    return DecisionOutcome(
        suggestion=to_contract(record, group_name, now=now),
        group_changed=previous["group_id"] != final["group_id"],
    )


def _changed_since(session: Session, ticket_id: int, since: datetime) -> bool:
    """True if the ticket's category, priority or group was edited after ``since``.

    Tickets have no updated_at column, so this reads the audit log: PATCH /tickets writes
    ``ticket.updated`` with the fields sent, and earlier AI decisions write
    ``ai_suggestion.*``.
    """
    rows = session.execute(
        select(AuditLog.action, AuditLog.details).where(
            AuditLog.entity_type == "ticket",
            AuditLog.entity_id == ticket_id,
            AuditLog.created_at > since,
            AuditLog.action.in_(("ticket.updated", *DECISION_ACTIONS)),
        )
    ).all()
    for action, details in rows:
        if action != "ticket.updated":
            return True
        try:
            fields = json.loads(details).get("fields", [])
        except (json.JSONDecodeError, AttributeError):
            return True  # unreadable entry: safer to call it stale
        if TRIAGE_FIELDS.intersection(fields):
            return True
    return False


def _reset_sla_due(session: Session, ticket: Ticket) -> None:
    """Resolution due time for the new priority, counted from when the ticket was created."""
    minutes = session.scalar(
        select(SLAPolicy.resolution_minutes).where(SLAPolicy.priority == ticket.priority)
    )
    if minutes is not None:
        ticket.sla_due_at = ticket.created_at + timedelta(minutes=minutes)
