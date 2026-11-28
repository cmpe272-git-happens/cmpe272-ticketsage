"""AI worker: runs AI triage on new tickets (#41).

Long-polls the ai-events queue, which gets TicketCreated and TicketResolved from the
ticket-events SNS topic (docs/events.md). For each new ticket:

1. Use the ``pending`` suggestion saved with the ticket (or save one, e.g. for tickets
   created before this), so the AI panel shows "AI is analysing this ticket".
2. Mask the ticket (PII and secrets, plus the requester's name and username).
3. Classify it, then suggest a fix from the knowledge base with cited sources (RAG).
4. Fill in the suggestion and write an ``ai_suggestion.created`` audit entry.

A message is deleted only after the suggestion is committed. Anything that fails (bad
JSON, an unknown schema version, a database error) is left on the queue, so SQS retries
it and moves it to ai-events-dlq after 3 receives. LLM errors are not failures here: they
are saved as a ``failed`` suggestion, so the agent handles the ticket manually.

The API saves the ``pending`` suggestion together with the ticket, so the AI panel shows
"AI is analysing" from the start; the worker fills that row in.

Safety net: every AI_WORKER_SWEEP_SECONDS the worker also looks for recent open tickets
with no finished suggestion (none, or only ``pending``), for example when publishing the
event failed, and triages them.

Usage (from backend/):
    python -m app.workers.ai                       # run until stopped (Ctrl+C)
    python -m app.workers.ai --once                # one poll and one sweep, then exit
    python -m app.workers.ai --backfill            # triage open tickets that have no
                                                   # suggestion yet (e.g. demo seed data)
"""

import argparse
import logging
import signal
import threading
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError
from pydantic import ValidationError
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.ai.classify import build_ticket_text, classify
from app.ai.duplicates import embed_missing, embed_ticket
from app.ai.injection import check_injection, rejected_for_injection
from app.ai.llm.base import LLM
from app.ai.rag import suggest_resolution
from app.ai.suggestions import save_suggestion, start_suggestion
from app.config import get_settings
from app.db import SessionLocal
from app.events.publisher import make_sqs_client
from app.events.schemas import EVENT_SCHEMA_VERSION, EventType, TicketEvent
from app.kb.embeddings import Embedder
from app.logging_config import configure_logging
from app.metrics import WORKER_MESSAGES, start_worker_metrics_server
from app.models.ai import AISuggestionRecord
from app.models.core import Ticket, User
from app.pii import MaskedText, mask_pii
from app.services.sla import set_triage_due
from app.services.tickets import audit
from app.taxonomy import AISuggestionStatus, Role

logger = logging.getLogger(__name__)

RECEIVE_ERROR_BACKOFF_SECONDS = 5.0
# The safety net leaves a ticket alone this long, so its TicketCreated event goes first.
SWEEP_GRACE = timedelta(seconds=30)
# ...and only looks this far back, so old tickets (e.g. demo seed data) are never triaged,
# and never cost LLM calls, by surprise. Use --backfill for those.
SWEEP_WINDOW = timedelta(hours=1)
CLOSED_STATUSES = ("resolved", "closed")


class AIWorker:
    """Consumes the ai-events queue and stores AI suggestions. One per process."""

    def __init__(
        self,
        sqs_client: Any,
        queue_name: str,
        session_factory: Callable[[], Session] = SessionLocal,
        *,
        embedder: Embedder,
        classify_llm: LLM,
        rag_llm: LLM,
        wait_seconds: int = 20,
        visibility_timeout: int | None = None,
    ) -> None:
        self._sqs = sqs_client
        self._queue_name = queue_name
        self._queue_url: str | None = None
        self._session_factory = session_factory
        self._embedder = embedder
        self._classify_llm = classify_llm
        self._rag_llm = rag_llm
        self._wait_seconds = wait_seconds
        # None uses the queue's own visibility timeout (30s); tests set 0 to retry at once.
        self._visibility_timeout = visibility_timeout

    @property
    def queue_url(self) -> str:
        if self._queue_url is None:
            self._queue_url = self._sqs.get_queue_url(QueueName=self._queue_name)["QueueUrl"]
        return self._queue_url

    # --- Queue ------------------------------------------------------------------------

    def poll_once(self) -> int:
        """Receive one message and handle it. Returns how many messages were handled.

        One at a time: a triage takes a few seconds, and a batch could outlast the 30 s
        visibility timeout and be delivered twice.
        """
        request: dict[str, Any] = {
            "QueueUrl": self.queue_url,
            "MaxNumberOfMessages": 1,
            "WaitTimeSeconds": self._wait_seconds,
            "MessageAttributeNames": ["All"],
        }
        if self._visibility_timeout is not None:
            request["VisibilityTimeout"] = self._visibility_timeout
        messages = self._sqs.receive_message(**request).get("Messages", [])
        handled = 0
        for message in messages:
            ok = self.handle_message(message)
            WORKER_MESSAGES.labels("ai", "handled" if ok else "failed").inc()
            handled += ok
        return handled

    def handle_message(self, message: dict[str, Any]) -> bool:
        """Handle one SQS message, then delete it. False leaves it for a retry or the DLQ."""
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
            if event.event_type == EventType.TICKET_CREATED:
                outcome = self.triage(event.ticket_id)
            else:
                # TicketResolved is for the feedback loop (#73); nothing to do yet.
                outcome = "ignored"
        except Exception:
            logger.exception(
                "Could not handle %s %s; it will be retried", event.event_type, event.event_id
            )
            return False

        logger.info(
            "Handled %s %s for ticket %s: %s",
            event.event_type,
            event.event_id,
            event.ticket_id,
            outcome,
        )
        try:
            self._sqs.delete_message(
                QueueUrl=self.queue_url, ReceiptHandle=message["ReceiptHandle"]
            )
        except (BotoCoreError, ClientError) as exc:
            # The suggestion is saved; a redelivery finds it and is skipped.
            logger.warning("Could not delete message %s: %s", message_id, exc)
            return False
        return True

    # --- Triage -----------------------------------------------------------------------

    def triage(self, ticket_id: int) -> str:
        """Classify a ticket and suggest a fix, unless it already has a suggestion.

        Returns what happened, for the log: the suggestion's status, "no_ticket" or
        "already_done". Safe to call twice for the same ticket (SQS delivers at least once).
        """
        with self._session_factory() as session:
            ticket = session.get(Ticket, ticket_id)
            if ticket is None:
                return "no_ticket"
            latest = session.scalar(
                select(AISuggestionRecord)
                .where(AISuggestionRecord.ticket_id == ticket_id)
                .order_by(AISuggestionRecord.created_at.desc(), AISuggestionRecord.id.desc())
                .limit(1)
            )
            if latest is not None and latest.status != AISuggestionStatus.PENDING:
                return "already_done"
            # Reuse a pending row left by an earlier attempt (e.g. the worker restarted).
            record = latest or start_suggestion(session, ticket_id)
            session.commit()  # the AI panel now shows "AI is analysing this ticket"

            # For duplicate detection (#70): local model, no LLM call.
            embed_ticket(session, ticket_id, masked_ticket(session, ticket), self._embedder)

            injection = check_injection(f"{ticket.title}\n{ticket.description}")
            if injection.flagged:
                # Never sent to the LLM: the agent triages it by hand (#66).
                logger.warning(
                    "Ticket %s looks like a prompt injection (%s); not sent to the LLM",
                    ticket_id,
                    ", ".join(injection.patterns),
                )
                classification, resolution = rejected_for_injection(), None
            else:
                text = masked_ticket(session, ticket)
                classification = classify(text, self._classify_llm)
                resolution = suggest_resolution(
                    session, text, self._embedder, self._rag_llm, role=Role.AGENT
                )
            save_suggestion(session, ticket_id, classification, resolution, record=record)
            # The triage deadline follows the AI's suggested priority (#188); the ticket's
            # own priority is still only set by an agent.
            if record.priority:
                set_triage_due(session, ticket, record.priority)
            audit(
                session,
                None,  # done by the system, not a person
                "ai_suggestion.created",
                ticket_id,
                {
                    # Labels, ids and counts only: never ticket text or the answer.
                    "suggestion_id": record.id,
                    "status": record.status,
                    "status_reason": record.status_reason,
                    "category": record.category,
                    "priority": record.priority,
                    "support_group_id": record.support_group_id,
                    "confidence": record.confidence,
                    "sources": [s["doc_id"] for s in record.sources],
                    "model": record.model,
                    "prompt_version": record.prompt_version,
                    "input_tokens": record.input_tokens,
                    "output_tokens": record.output_tokens,
                    "latency_ms": round(record.latency_ms),
                    "injection_patterns": list(injection.patterns),
                },
            )
            session.commit()
            return record.status

    def sweep(self, *, now: datetime | None = None, window: timedelta | None = SWEEP_WINDOW) -> int:
        """Triage open tickets with no finished suggestion. Returns how many were done.

        Catches tickets whose TicketCreated event never arrived: they have no suggestion,
        or only the ``pending`` row the API saved. ``window=None`` looks at every open
        ticket (--backfill).
        """
        now = now or datetime.now(UTC)
        query = (
            select(Ticket.id)
            .where(
                Ticket.status.not_in(CLOSED_STATUSES),
                Ticket.created_at <= now - SWEEP_GRACE,
                ~exists().where(
                    AISuggestionRecord.ticket_id == Ticket.id,
                    AISuggestionRecord.status != AISuggestionStatus.PENDING.value,
                ),
            )
            .order_by(Ticket.created_at)
        )
        if window is not None:
            query = query.where(Ticket.created_at >= now - window)
        with self._session_factory() as session:
            ticket_ids = list(session.scalars(query))
        for ticket_id in ticket_ids:
            try:
                outcome = self.triage(ticket_id)
            except Exception:
                logger.exception("Safety net: could not triage ticket %s", ticket_id)
                continue
            logger.info("Safety net: triaged ticket %s with no suggestion: %s", ticket_id, outcome)
        return len(ticket_ids)

    def run(self, stop: threading.Event, *, sweep_seconds: float = 60.0) -> None:
        """Poll until ``stop`` is set, with a safety-net sweep every ``sweep_seconds``."""
        logger.info("AI worker listening on %s", self._queue_name)
        next_sweep = 0.0
        while not stop.is_set():
            if time.monotonic() >= next_sweep:
                try:
                    self.sweep()
                except Exception:
                    logger.exception("Safety-net sweep failed; trying again later")
                next_sweep = time.monotonic() + sweep_seconds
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
        logger.info("AI worker stopped")


def masked_ticket(session: Session, ticket: Ticket) -> MaskedText:
    """The ticket as the LLM sees it: PII and secrets masked, including the requester's
    own name and username (the part of their email before the @)."""
    requester = session.get(User, ticket.requester_id)
    names = [requester.name] if requester and requester.name else []
    usernames = [requester.email.split("@")[0]] if requester and requester.email else []
    return mask_pii(
        build_ticket_text(ticket.title, ticket.description, ticket.type),
        names=names,
        usernames=usernames,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run AI triage on new tickets.")
    parser.add_argument("--once", action="store_true", help="One poll and one sweep, then exit")
    parser.add_argument(
        "--backfill",
        action="store_true",
        help="Triage every open ticket that has no suggestion yet, then exit",
    )
    parser.add_argument(
        "--embed-missing",
        action="store_true",
        help="Embed open tickets that have no embedding yet (duplicate detection), then exit."
        " No LLM calls",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Needed for --backfill with a real LLM (about 2 calls per ticket)",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    # Imported here so --help works without loading the LLM SDKs or the embedding model.
    from app.ai.llm.factory import get_classify_llm, get_rag_llm
    from app.kb.embeddings import SentenceTransformerEmbedder

    worker = AIWorker(
        make_sqs_client(settings),
        settings.sqs_ai_queue_name,
        embedder=SentenceTransformerEmbedder(),
        classify_llm=get_classify_llm(settings),
        rag_llm=get_rag_llm(settings),
        wait_seconds=settings.ai_worker_wait_seconds,
    )
    provider = settings.llm_provider.strip().lower()
    logger.info("AI worker using LLM provider %s", provider)

    if args.embed_missing:
        with SessionLocal() as session:
            done = embed_missing(session, worker._embedder, masked_ticket)
        logger.info("Embedded %d open ticket(s) for duplicate detection", done)
        return 0
    if args.backfill:
        if provider != "fake" and not args.confirm:
            logger.error(
                "--backfill with %s calls the LLM about twice per open ticket; "
                "run again with --confirm",
                provider,
            )
            return 2
        done = worker.sweep(window=None)
        logger.info("Backfill: triaged %d open ticket(s)", done)
        return 0
    if args.once:
        worker.sweep()
        worker.poll_once()
        return 0

    if start_worker_metrics_server(settings.worker_metrics_port):
        logger.info("Serving metrics on port %d", settings.worker_metrics_port)
    stop = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())
    worker.run(stop, sweep_seconds=settings.ai_worker_sweep_seconds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
