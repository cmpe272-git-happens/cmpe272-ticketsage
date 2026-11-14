"""The envelope shared by every ticket event. docs/events.md is the human-readable spec."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

# Bump when a field is removed or changes meaning; consumers check it.
EVENT_SCHEMA_VERSION = 1


class EventType(StrEnum):
    TICKET_CREATED = "TicketCreated"
    TICKET_ASSIGNED = "TicketAssigned"
    TICKET_STATUS_CHANGED = "TicketStatusChanged"
    COMMENT_ADDED = "CommentAdded"
    SLA_WARNING = "SLAWarning"
    SLA_BREACHED = "SLABreached"
    TICKET_RESOLVED = "TicketResolved"
    TICKET_CLOSED = "TicketClosed"


class TicketEvent(BaseModel):
    """One event as it travels on the ticket-events queue (the SQS message body)."""

    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    event_type: EventType
    schema_version: int = EVENT_SCHEMA_VERSION
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    ticket_id: int
    # User who caused the event; None for system events (SLA monitor, AI).
    actor_id: int | None = None
    # Event-specific fields, listed per event type in docs/events.md.
    data: dict[str, Any] = Field(default_factory=dict)

    def to_message_body(self) -> str:
        return self.model_dump_json()

    @classmethod
    def from_message_body(cls, body: str) -> "TicketEvent":
        return cls.model_validate_json(body)
