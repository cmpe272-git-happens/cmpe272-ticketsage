"""Notification worker against LocalStack and Postgres, the services in Docker Compose.

Start them with `docker compose -f infra/docker-compose.yml up -d db localstack`. The tests
are skipped when LocalStack isn't reachable at LOCALSTACK_URL (default
http://localhost:4566) or Postgres isn't reachable.
"""

import time

import boto3
import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import engine
from app.events import EventPublisher, EventType
from app.models.notification import Notification
from app.workers.notifications import NotificationWorker, create_notification_tables
from tests.test_event_publisher_localstack import DLQ, LOCALSTACK_URL, QUEUE, localstack_running

pytestmark = pytest.mark.skipif(
    not localstack_running(), reason=f"LocalStack not reachable at {LOCALSTACK_URL}"
)


@pytest.fixture
def sqs():
    client = boto3.client(
        "sqs",
        region_name="us-west-2",
        endpoint_url=LOCALSTACK_URL,
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )
    for name in (QUEUE, DLQ):
        client.purge_queue(QueueUrl=client.get_queue_url(QueueName=name)["QueueUrl"])
    return client


@pytest.fixture
def connection():
    try:
        conn = engine.connect()
    except OperationalError:
        pytest.skip("Postgres is not reachable")
    transaction = conn.begin()
    create_notification_tables(conn)
    conn.execute(delete(Notification))
    try:
        yield conn
    finally:
        transaction.rollback()
        conn.close()


def make_worker(sqs, connection):
    return NotificationWorker(
        sqs,
        QUEUE,
        lambda: Session(bind=connection, join_transaction_mode="create_savepoint"),
        lookup=lambda session, ticket_id: None,
        wait_seconds=1,
        visibility_timeout=0,
    )


def test_ticket_created_reaches_notifications_table(sqs, connection):
    EventPublisher(sqs, QUEUE).publish(
        EventType.TICKET_CREATED,
        {"ticket_id": 201, "actor_id": 4, "data": {"title": "Printer jam", "requester_id": 4}},
    )

    assert make_worker(sqs, connection).poll_once() == 1

    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        [row] = session.scalars(select(Notification))
    assert (row.user_id, row.ticket_id) == (4, 201)
    assert row.message == 'We received your ticket #201 "Printer jam".'


def test_poison_message_ends_up_in_dlq(sqs, connection):
    queue_url = sqs.get_queue_url(QueueName=QUEUE)["QueueUrl"]
    sqs.send_message(QueueUrl=queue_url, MessageBody="not an event")
    worker = make_worker(sqs, connection)

    # The worker fails to read it three times and never deletes it.
    for _ in range(3):
        assert worker.poll_once() == 0

    dlq_url = sqs.get_queue_url(QueueName=DLQ)["QueueUrl"]
    deadline = time.time() + 10
    dead = []
    while not dead and time.time() < deadline:
        worker.poll_once()  # the fourth receive triggers the redrive
        dead = sqs.receive_message(QueueUrl=dlq_url, WaitTimeSeconds=1).get("Messages", [])
    assert [message["Body"] for message in dead] == ["not an event"]
