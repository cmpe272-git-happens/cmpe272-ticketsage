"""The demo seed builds personas and tickets in every state, and re-runs safely.

Runs on a throwaway database. Skipped if Postgres isn't reachable.
"""

import uuid
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.db import Base, engine
from app.demo_seed import DEMO_TICKETS, PERSONAS, demo_numbers, seed_demo
from app.models import (
    AuditLog,
    Notification,
    Ticket,
    TicketComment,
    TicketStatusHistory,
    User,
)
from app.services.tickets import ALLOWED_TRANSITIONS
from app.taxonomy import TicketStatus
from app.workers.sla_monitor import monitor_slas
from seed import seed_base

NOW = datetime(2026, 11, 28, 18, 0, tzinfo=UTC)


@pytest.fixture
def db() -> Iterator[Session]:
    """A session on an empty database with all tables, dropped afterwards."""
    name = f"ticketsage_seed_{uuid.uuid4().hex[:8]}"
    admin = engine.execution_options(isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    except OperationalError:
        pytest.skip("Postgres not reachable; start it with docker compose")

    scratch = create_engine(make_url(engine.url).set(database=name))
    try:
        with scratch.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(scratch)
        with sessionmaker(bind=scratch, expire_on_commit=False)() as session:
            seed_base(session)
            yield session
    finally:
        scratch.dispose()
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


def _demo_tickets(db: Session) -> list[Ticket]:
    return list(db.scalars(select(Ticket).where(Ticket.number.in_(demo_numbers()))))


def test_demo_seed_covers_every_status_group_and_persona(db: Session) -> None:
    assert seed_demo(db, now=NOW) == len(DEMO_TICKETS)
    db.commit()

    tickets = _demo_tickets(db)
    assert len(tickets) == len(DEMO_TICKETS)
    assert set(Counter(t.status for t in tickets)) == set(TicketStatus)
    assert len({t.group_id for t in tickets}) == 4
    assert {t.priority for t in tickets} == {"low", "medium", "high", "critical"}
    emails = {p.email for p in PERSONAS}
    assert len(list(db.scalars(select(User).where(User.email.in_(emails))))) == len(PERSONAS)

    for ticket in tickets:
        assert ticket.created_at < NOW
        if ticket.status == "new":
            assert ticket.assignee_id is None
        else:
            assert ticket.assignee_id is not None
        assert (ticket.resolved_at is not None) == (ticket.status in ("resolved", "closed"))
        assert (ticket.closed_at is not None) == (ticket.status == "closed")


def test_status_history_follows_the_lifecycle(db: Session) -> None:
    seed_demo(db, now=NOW)
    db.commit()

    for ticket in _demo_tickets(db):
        history = list(
            db.scalars(
                select(TicketStatusHistory)
                .where(TicketStatusHistory.ticket_id == ticket.id)
                .order_by(TicketStatusHistory.changed_at)
            )
        )
        current = TicketStatus.NEW
        for entry in history:
            assert entry.from_status == current
            assert TicketStatus(entry.to_status) in ALLOWED_TRANSITIONS[current]
            assert ticket.created_at < entry.changed_at < NOW
            current = TicketStatus(entry.to_status)
        assert current == ticket.status

        actions = set(db.scalars(select(AuditLog.action).where(AuditLog.entity_id == ticket.id)))
        assert "ticket.created" in actions


def test_seeded_notifications_name_the_ticket_number(db: Session) -> None:
    """The bell shows INC-5006 like the live notifications do, not the database id (#199)."""
    seed_demo(db, now=NOW)
    db.commit()

    for ticket in _demo_tickets(db):
        messages = list(
            db.scalars(select(Notification.message).where(Notification.ticket_id == ticket.id))
        )
        assert messages
        for message in messages:
            assert ticket.number in message
            assert f"#{ticket.id}" not in message


def test_open_tickets_near_and_past_sla(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    seed_demo(db, now=NOW)
    db.commit()
    tickets = _demo_tickets(db)
    breached = [t for t in tickets if t.sla_breached]
    assert len(breached) == 2
    assert all(t.sla_due_at < NOW and t.status not in ("resolved", "closed") for t in breached)
    assert all(t.sla_due_at > t.resolved_at for t in tickets if t.resolved_at)

    events = []
    monkeypatch.setattr(
        "app.workers.sla_monitor.publish", lambda event, payload: events.append(event)
    )
    # The SLA monitor warns about the near-breach tickets right away ...
    assert monitor_slas(db, NOW) == (4, 0)
    # ... and about one more a few minutes into the demo.
    assert monitor_slas(db, NOW + timedelta(minutes=7)) == (1, 0)
    assert events == ["SLAWarning"] * 5


def test_demo_seed_is_safe_to_rerun_and_reset(db: Session) -> None:
    seed_demo(db, now=NOW)
    db.commit()
    first_ids = {t.id for t in _demo_tickets(db)}

    assert seed_demo(db, now=NOW) == 0
    assert len(_demo_tickets(db)) == len(DEMO_TICKETS)

    later = NOW + timedelta(days=1)
    assert seed_demo(db, now=later, reset=True) == len(DEMO_TICKETS)
    db.commit()
    tickets = _demo_tickets(db)
    assert len(tickets) == len(DEMO_TICKETS)
    assert not first_ids & {t.id for t in tickets}
    # The SLA timers restart from the new seed time.
    assert max(t.created_at for t in tickets) > NOW
    # Nothing attached to the deleted tickets is left behind.
    for model, column in (
        (TicketComment, TicketComment.ticket_id),
        (TicketStatusHistory, TicketStatusHistory.ticket_id),
        (Notification, Notification.ticket_id),
        (AuditLog, AuditLog.entity_id),
    ):
        count = db.scalar(select(func.count()).select_from(model).where(column.in_(first_ids)))
        assert count == 0
    assert len(list(db.scalars(select(User).where(User.role == "agent")))) == 3 + 4
