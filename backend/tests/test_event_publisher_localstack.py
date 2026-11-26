"""Publisher test against LocalStack, the SQS used by Docker Compose.

Start it with `docker compose -f infra/docker-compose.yml up -d localstack`. The tests
are skipped when LocalStack isn't reachable at LOCALSTACK_URL (default
http://localhost:4566). They use the queues made by infra/localstack/init-sqs.sh.
"""

import json
import os
import time
import urllib.request

import boto3
import pytest

from app.events import EventPublisher, EventType

LOCALSTACK_URL = os.environ.get("LOCALSTACK_URL", "http://localhost:4566")
QUEUE = "ticket-events"
DLQ = "ticket-events-dlq"


def localstack_running() -> bool:
    try:
        with urllib.request.urlopen(f"{LOCALSTACK_URL}/_localstack/health", timeout=2):
            return True
    except Exception:
        return False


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


def receive(sqs, queue_name, wait_seconds=1):
    url = sqs.get_queue_url(QueueName=queue_name)["QueueUrl"]
    return sqs.receive_message(
        QueueUrl=url,
        MaxNumberOfMessages=10,
        WaitTimeSeconds=wait_seconds,
        VisibilityTimeout=0,
        MessageAttributeNames=["All"],
    ).get("Messages", [])


def test_publish_reaches_ticket_events_queue(sqs):
    event = EventPublisher(sqs, QUEUE).publish(
        EventType.TICKET_CREATED, {"ticket_id": 101, "actor_id": 1, "data": {"title": "VPN"}}
    )

    [message] = receive(sqs, QUEUE)
    body = json.loads(message["Body"])
    assert body["event_id"] == str(event.event_id)
    assert body["event_type"] == "TicketCreated"
    assert message["MessageAttributes"]["event_type"]["StringValue"] == "TicketCreated"


def test_unprocessed_message_moves_to_dlq_after_three_receives(sqs):
    EventPublisher(sqs, QUEUE).publish(EventType.TICKET_CLOSED, {"ticket_id": 102})

    # A consumer that keeps failing: receive without deleting, three times.
    for _ in range(3):
        assert len(receive(sqs, QUEUE)) == 1

    # The fourth receive triggers the redrive, so the message is now in the DLQ.
    deadline = time.time() + 10
    dead = []
    while not dead and time.time() < deadline:
        assert receive(sqs, QUEUE, wait_seconds=0) == []
        dead = receive(sqs, DLQ)
    assert len(dead) == 1
    assert json.loads(dead[0]["Body"])["ticket_id"] == 102
