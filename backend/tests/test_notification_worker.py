"""Notification worker tests: moto's in-memory SQS and a real Postgres database.

Each test runs inside a transaction that is rolled back, so the database is left
unchanged. Tests are skipped if Postgres isn't reachable.
"""

import json
from collections.abc import Iterator

import boto3
import pytest
from moto import mock_aws
from sqlalchemy import Connection, delete, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import engine
from app.events import EventPublisher, EventType, TicketEvent
from app.models.notification import Notification
from app.workers.notifications import (
    NotificationWorker,
    TicketParticipants,
    create_notification_tables,
    lookup_ticket_participants,
)

QUEUE = "ticket-events"
REQUESTER = 10
AGENT = 20


@pytest.fixture
def connection() -> Iterator[Connection]:
    try:
        conn = engine.connect()
    except OperationalError:
        pytest.skip("Postgres is not reachable")
    transaction = conn.begin()
    create_notification_tables(conn)
    conn.execute(delete(Notification))  # start empty; undone by the rollback below
    try:
        yield conn
    finally:
        transaction.rollback()
        conn.close()


@pytest.fixture
def sqs(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    with mock_aws():
        client = boto3.client("sqs", region_name="us-west-2")
        client.create_queue(QueueName=QUEUE)
        yield client


def fake_lookup(session, ticket_id):
    return TicketParticipants(requester_id=REQUESTER, assignee_id=AGENT)


def make_worker(sqs, connection, **kwargs) -> NotificationWorker:
    kwargs.setdefault("lookup", fake_lookup)
    return NotificationWorker(
        sqs,
        QUEUE,
        # commit() inside the worker only releases a savepoint of the test transaction.
        lambda: Session(bind=connection, join_transaction_mode="create_savepoint"),
        wait_seconds=0,
        visibility_timeout=0,
        **kwargs,
    )


def notifications(connection) -> list[Notification]:
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        return list(session.scalars(select(Notification).order_by(Notification.user_id)))


def queue_size(sqs) -> int:
    url = sqs.get_queue_url(QueueName=QUEUE)["QueueUrl"]
    attributes = sqs.get_queue_attributes(
        QueueUrl=url,
        AttributeNames=["ApproximateNumberOfMessages", "ApproximateNumberOfMessagesNotVisible"],
    )["Attributes"]
    return sum(int(value) for value in attributes.values())


def send_raw(sqs, body: str) -> None:
    sqs.send_message(QueueUrl=sqs.get_queue_url(QueueName=QUEUE)["QueueUrl"], MessageBody=body)


def test_event_becomes_notification_and_message_is_deleted(sqs, connection):
    event = EventPublisher(sqs, QUEUE).publish(
        EventType.TICKET_ASSIGNED,
        {"ticket_id": 7, "actor_id": 1, "data": {"assignee_id": AGENT, "support_group": "Cloud"}},
    )

    assert make_worker(sqs, connection).poll_once() == 1

    rows = notifications(connection)
    assert [(row.user_id, row.message) for row in rows] == [
        (REQUESTER, "Your ticket #7 was assigned to Cloud."),
        (AGENT, "Ticket #7 was assigned to you."),
    ]
    assert all(row.ticket_id == 7 and row.event_id == event.event_id for row in rows)
    assert all(row.event_type == "TicketAssigned" and row.read is False for row in rows)
    assert queue_size(sqs) == 0


def test_ticket_created_does_not_need_the_tickets_table(sqs, connection):
    def failing_lookup(session, ticket_id):
        raise AssertionError("TicketCreated carries the requester; no lookup needed")

    EventPublisher(sqs, QUEUE).publish(
        EventType.TICKET_CREATED,
        {
            "ticket_id": 8,
            "actor_id": REQUESTER,
            "data": {"title": "VPN", "requester_id": REQUESTER},
        },
    )

    make_worker(sqs, connection, lookup=failing_lookup).poll_once()

    [row] = notifications(connection)
    assert row.user_id == REQUESTER


def test_redelivered_event_is_not_notified_twice(sqs, connection):
    event = TicketEvent(event_type=EventType.TICKET_CLOSED, ticket_id=9, actor_id=AGENT)
    worker = make_worker(sqs, connection)

    send_raw(sqs, event.to_message_body())
    send_raw(sqs, event.to_message_body())  # SQS delivers at least once
    assert worker.poll_once() == 2

    assert len(notifications(connection)) == 1
    assert queue_size(sqs) == 0


def test_event_with_no_recipients_is_still_deleted(sqs, connection):
    EventPublisher(sqs, QUEUE).publish(EventType.SLA_WARNING, {"ticket_id": 10})

    make_worker(sqs, connection, lookup=lambda session, ticket_id: None).poll_once()

    assert notifications(connection) == []
    assert queue_size(sqs) == 0


@pytest.mark.parametrize(
    "body",
    [
        "not json",
        json.dumps({"event_type": "TicketExploded", "ticket_id": 1}),
        TicketEvent(event_type=EventType.TICKET_CLOSED, ticket_id=1)
        .model_copy(update={"schema_version": 99})
        .to_message_body(),
    ],
    ids=["bad-json", "unknown-event-type", "unknown-schema-version"],
)
def test_bad_messages_stay_on_the_queue_for_the_dlq(sqs, connection, body):
    send_raw(sqs, body)

    assert make_worker(sqs, connection).poll_once() == 0

    assert notifications(connection) == []
    assert queue_size(sqs) == 1


def test_database_error_leaves_message_for_retry(sqs, connection):
    def broken_lookup(session, ticket_id):
        raise OperationalError("SELECT", {}, Exception("database is down"))

    EventPublisher(sqs, QUEUE).publish(EventType.TICKET_RESOLVED, {"ticket_id": 11})

    assert make_worker(sqs, connection, lookup=broken_lookup).poll_once() == 0

    assert queue_size(sqs) == 1
    # Once the database is back, the retry succeeds.
    assert make_worker(sqs, connection).poll_once() == 1
    assert [row.user_id for row in notifications(connection)] == [REQUESTER]


def test_lookup_returns_none_until_the_tickets_table_exists(connection):
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        if session.execute(text("SELECT to_regclass('tickets')")).scalar() is not None:
            pytest.skip("the tickets table exists in this database")
        assert lookup_ticket_participants(session, 1) is None


def test_lookup_reads_requester_and_assignee_from_tickets(connection):
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        if session.execute(text("SELECT to_regclass('tickets')")).scalar() is not None:
            pytest.skip("the tickets table exists in this database")
        # Stand-in for the real table (Week 1 task 12); dropped by the rollback.
        session.execute(
            text(
                "CREATE TABLE tickets"
                " (id int PRIMARY KEY, number text, requester_id int, assignee_id int)"
            )
        )
        session.execute(text("INSERT INTO tickets VALUES (1, 'INC-1001', 10, NULL)"))

        assert lookup_ticket_participants(session, 1) == TicketParticipants(10, None, "INC-1001")
        assert lookup_ticket_participants(session, 2) is None
