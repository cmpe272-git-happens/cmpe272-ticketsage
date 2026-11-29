"""Notification worker: turns ticket events into in-app notifications.

Long-polls the ticket-events queue, works out who should hear about each event, writes
one `notifications` row per person and logs every event. A message is deleted only after
its rows are committed; anything that fails (bad JSON, an unknown schema version, a
database error) is left on the queue, so SQS retries it and moves it to
ticket-events-dlq after 3 receives. See docs/events.md.

Usage (from backend/):
    python -m app.workers.notifications                  # run until stopped (Ctrl+C)
    python -m app.workers.notifications --once           # one poll, then exit
    python -m app.workers.notifications --create-tables  # dev only, until the migration exists
"""

import argparse
import logging
import signal
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError
from sqlalchemy import Connection, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Base, SessionLocal
from app.events.publisher import make_sqs_client
from app.events.schemas import EVENT_SCHEMA_VERSION, EventType, TicketEvent
from app.logging_config import configure_logging
from app.metrics import WORKER_MESSAGES, start_worker_metrics_server
from app.models.notification import Notification

logger = logging.getLogger(__name__)

# Seconds to wait after a failed receive (e.g. LocalStack still starting) before retrying.
RECEIVE_ERROR_BACKOFF_SECONDS = 5.0


@dataclass(frozen=True)
class TicketParticipants:
    """The people on a ticket who may be notified, and the number messages show."""

    requester_id: int | None
    assignee_id: int | None
    number: str | None = None


@dataclass(frozen=True)
class PlannedNotification:
    user_id: int
    message: str


# Looks up a ticket's requester and assignee. Returns None if the ticket isn't found.
TicketLookup = Callable[[Session, int], TicketParticipants | None]


def lookup_ticket_participants(session: Session, ticket_id: int) -> TicketParticipants | None:
    """Read the requester, assignee and ticket number from the tickets table.

    Returns None while the tickets table doesn't exist yet (Week 1 task 12), so events
    that need it are logged but notify nobody until then.
    """
    if session.execute(text("SELECT to_regclass('tickets')")).scalar() is None:
        return None
    row = session.execute(
        text("SELECT requester_id, assignee_id, number FROM tickets WHERE id = :id"),
        {"id": ticket_id},
    ).first()
    return TicketParticipants(row.requester_id, row.assignee_id, row.number) if row else None


def _status_label(status: Any) -> str:
    return str(status).replace("_", " ") if status else "updated"


def plan_notifications(
    event: TicketEvent, participants: TicketParticipants | None
) -> list[PlannedNotification]:
    """Decide who hears about `event` and what they read.

    The person who caused the event is never notified about it, except for the
    "ticket received" confirmation a requester gets on TicketCreated.
    """
    data = event.data
    # The number people see on every page (INC-1025); the id only if the number is unknown.
    ticket = (
        (participants.number if participants else None)
        or data.get("number")
        or f"#{event.ticket_id}"
    )
    requester = participants.requester_id if participants else None
    assignee = participants.assignee_id if participants else None
    planned: list[tuple[int | None, str]] = []

    match event.event_type:
        case EventType.TICKET_CREATED:
            title = data.get("title")
            about = f' "{title}"' if title else ""
            requester_id = data.get("requester_id", event.actor_id)
            return _dedupe([(requester_id, f"We received your ticket {ticket}{about}.")])
        case EventType.TICKET_ASSIGNED:
            group = data.get("support_group")
            assignee_id = data.get("assignee_id")
            new_assignee = assignee_id is not None and (
                "previous_assignee_id" not in data
                or assignee_id != data.get("previous_assignee_id")
            )
            if new_assignee:
                planned.append((assignee_id, f"Ticket {ticket} was assigned to you."))
                planned.append(
                    (
                        requester,
                        f"Your ticket {ticket} was assigned to {group or 'a support agent'}.",
                    )
                )
            else:
                # Only the group changed, e.g. an agent accepted the AI's routing.
                planned.append(
                    (requester, f"Your ticket {ticket} was routed to {group or 'a support team'}.")
                )
        case EventType.TICKET_STATUS_CHANGED:
            to_status = data.get("to_status")
            # TicketResolved / TicketClosed carry the outcome and TicketAssigned already says
            # who took it, so don't notify twice.
            if to_status not in ("resolved", "closed", "assigned"):
                planned.append(
                    (requester, f"Your ticket {ticket} is now {_status_label(to_status)}.")
                )
        case EventType.COMMENT_ADDED:
            author = data.get("author_id", event.actor_id)
            planned.append((assignee, f"New comment on ticket {ticket}."))
            if not data.get("internal", False):
                planned.append((requester, f"New comment on your ticket {ticket}."))
            planned = [(user, msg) for user, msg in planned if user != author]
        case EventType.SLA_WARNING | EventType.SLA_BREACHED if data.get("kind") == "triage":
            # Nobody has triaged it yet (#188): tell the agents the monitor picked.
            if event.event_type == EventType.SLA_WARNING:
                minutes = data.get("minutes_remaining")
                when = f"within {minutes} minutes" if minutes is not None else "soon"
                message = f"Triage due: ticket {ticket} needs triage {when}."
            else:
                minutes = data.get("minutes_overdue")
                by = f" by {minutes} minutes" if minutes is not None else ""
                message = f"Triage overdue: ticket {ticket} is waiting for triage{by}."
            planned.extend((user_id, message) for user_id in data.get("notify_user_ids", []))
        case EventType.SLA_WARNING:
            minutes = data.get("minutes_remaining")
            when = f"in {minutes} minutes" if minutes is not None else "soon"
            planned.append((assignee, f"SLA warning: ticket {ticket} is due {when}."))
        case EventType.SLA_BREACHED:
            minutes = data.get("minutes_overdue")
            by = f" by {minutes} minutes" if minutes is not None else ""
            planned.append((assignee, f"SLA breached: ticket {ticket} is overdue{by}."))
        case EventType.TICKET_RESOLVED:
            resolution = data.get("resolution")
            detail = f" Resolution: {resolution}" if resolution else ""
            planned.append((requester, f"Your ticket {ticket} was resolved.{detail}"))
        case EventType.TICKET_CLOSED:
            planned.append((requester, f"Your ticket {ticket} was closed."))

    return _dedupe([(user, msg) for user, msg in planned if user != event.actor_id])


def _dedupe(planned: Sequence[tuple[int | None, str]]) -> list[PlannedNotification]:
    """Drop missing users and keep only the first message for each user."""
    result: dict[int, PlannedNotification] = {}
    for user_id, message in planned:
        if user_id is not None and user_id not in result:
            result[user_id] = PlannedNotification(int(user_id), message[:500])
    return list(result.values())


def _needs_participants(event: TicketEvent) -> bool:
    return event.event_type not in (EventType.TICKET_CREATED,)


def create_notification_tables(connection: Connection) -> None:
    """Create the notifications table if missing.

    Temporary helper for local development and tests. Once the Alembic migration exists,
    use ``alembic upgrade head`` instead.
    """
    Base.metadata.create_all(connection, tables=[Notification.__table__])


class NotificationWorker:
    """Consumes the ticket-events queue and writes notifications. One per process."""

    def __init__(
        self,
        sqs_client: Any,
        queue_name: str,
        session_factory: Callable[[], Session] = SessionLocal,
        *,
        lookup: TicketLookup = lookup_ticket_participants,
        wait_seconds: int = 20,
        batch_size: int = 10,
        visibility_timeout: int | None = None,
    ) -> None:
        self._sqs = sqs_client
        self._queue_name = queue_name
        self._queue_url: str | None = None
        self._session_factory = session_factory
        self._lookup = lookup
        self._wait_seconds = wait_seconds
        self._batch_size = batch_size
        # None uses the queue's own visibility timeout (30s); tests set 0 to retry at once.
        self._visibility_timeout = visibility_timeout

    @property
    def queue_url(self) -> str:
        if self._queue_url is None:
            self._queue_url = self._sqs.get_queue_url(QueueName=self._queue_name)["QueueUrl"]
        return self._queue_url

    def poll_once(self) -> int:
        """Receive one batch and handle it. Returns how many messages were handled."""
        request: dict[str, Any] = {
            "QueueUrl": self.queue_url,
            "MaxNumberOfMessages": self._batch_size,
            "WaitTimeSeconds": self._wait_seconds,
            "MessageAttributeNames": ["All"],
        }
        if self._visibility_timeout is not None:
            request["VisibilityTimeout"] = self._visibility_timeout
        messages = self._sqs.receive_message(**request).get("Messages", [])
        handled = 0
        for message in messages:
            ok = self.handle_message(message)
            WORKER_MESSAGES.labels("notifications", "handled" if ok else "failed").inc()
            handled += ok
        return handled

    def handle_message(self, message: dict[str, Any]) -> bool:
        """Write the notifications for one SQS message, then delete it.

        Returns True if the message was handled and deleted. On failure the message is
        left on the queue so SQS retries it and, after 3 receives, moves it to the DLQ.
        """
        message_id = message.get("MessageId")
        try:
            event = TicketEvent.from_message_body(message["Body"])
        except (KeyError, ValidationError) as exc:
            logger.error(
                "Skipping unreadable message %s, leaving it for the DLQ: %s", message_id, exc
            )
            return False
        if event.schema_version != EVENT_SCHEMA_VERSION:
            logger.error(
                "Skipping %s %s with schema_version %s (expected %s), leaving it for the DLQ",
                event.event_type,
                event.event_id,
                event.schema_version,
                EVENT_SCHEMA_VERSION,
            )
            return False

        try:
            created = self._store(event)
        except Exception:
            logger.exception(
                "Could not store notifications for %s %s; it will be retried",
                event.event_type,
                event.event_id,
            )
            return False

        logger.info(
            "Handled %s %s for ticket %s (actor %s): %d notification(s)",
            event.event_type,
            event.event_id,
            event.ticket_id,
            event.actor_id,
            created,
        )
        try:
            self._sqs.delete_message(
                QueueUrl=self.queue_url, ReceiptHandle=message["ReceiptHandle"]
            )
        except (BotoCoreError, ClientError) as exc:
            # The rows are saved; a redelivery is skipped by the unique (event_id, user_id).
            logger.warning("Could not delete message %s: %s", message_id, exc)
            return False
        return True

    def _store(self, event: TicketEvent) -> int:
        """Insert this event's notifications and commit. Returns the number of new rows."""
        with self._session_factory() as session:
            participants = (
                self._lookup(session, event.ticket_id) if _needs_participants(event) else None
            )
            planned = plan_notifications(event, participants)
            if not planned:
                session.commit()
                return 0
            statement = (
                insert(Notification)
                .values(
                    [
                        {
                            "user_id": item.user_id,
                            "ticket_id": event.ticket_id,
                            "event_id": event.event_id,
                            "event_type": str(event.event_type),
                            "message": item.message,
                        }
                        for item in planned
                    ]
                )
                .on_conflict_do_nothing(constraint="uq_notifications_event_user")
                .returning(Notification.id)
            )
            created = len(session.execute(statement).all())
            session.commit()
            return created

    def run(self, stop: threading.Event) -> None:
        """Poll until `stop` is set. Receive errors are logged and retried."""
        logger.info("Notification worker listening on %s", self._queue_name)
        while not stop.is_set():
            try:
                self.poll_once()
            except (BotoCoreError, ClientError) as exc:
                logger.warning(
                    "Receiving from %s failed, retrying in %.0fs: %s",
                    self._queue_name,
                    RECEIVE_ERROR_BACKOFF_SECONDS,
                    exc,
                )
                self._queue_url = None  # the queue may have been recreated
                stop.wait(RECEIVE_ERROR_BACKOFF_SECONDS)
        logger.info("Notification worker stopped")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Turn ticket events into notifications.")
    parser.add_argument(
        "--create-tables",
        action="store_true",
        help="Dev only: create the notifications table without Alembic",
    )
    parser.add_argument("--once", action="store_true", help="Poll once, then exit")
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    if args.create_tables:
        with SessionLocal() as session:
            create_notification_tables(session.connection())
            session.commit()

    worker = NotificationWorker(
        make_sqs_client(settings),
        settings.sqs_queue_name,
        wait_seconds=settings.notification_wait_seconds,
    )
    if args.once:
        worker.poll_once()
        return 0

    if start_worker_metrics_server(settings.worker_metrics_port):
        logger.info("Serving metrics on port %d", settings.worker_metrics_port)
    stop = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())
    worker.run(stop)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
