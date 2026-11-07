"""Ticket events published to SQS (see docs/events.md).

Usage from a service:

    from app.events import EventType, publish

    publish(EventType.TICKET_CREATED, {"ticket_id": 42, "actor_id": 7, "data": {...}})
"""

from app.events.publisher import EventPublisher, PublishError, get_publisher, publish
from app.events.schemas import EVENT_SCHEMA_VERSION, EventType, TicketEvent

__all__ = [
    "EVENT_SCHEMA_VERSION",
    "EventPublisher",
    "EventType",
    "PublishError",
    "TicketEvent",
    "get_publisher",
    "publish",
]
