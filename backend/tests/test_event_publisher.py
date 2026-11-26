"""Unit tests for the event schema and publisher, using moto's in-memory SQS."""

import json
from uuid import UUID

import boto3
import pytest
from botocore.exceptions import ClientError, EndpointConnectionError
from moto import mock_aws
from pydantic import ValidationError

from app.events import EventPublisher, EventType, PublishError, TicketEvent

QUEUE = "ticket-events"


@pytest.fixture
def sqs(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    with mock_aws():
        client = boto3.client("sqs", region_name="us-west-2")
        client.create_queue(QueueName=QUEUE)
        yield client


def receive_all(sqs, queue_name=QUEUE):
    url = sqs.get_queue_url(QueueName=queue_name)["QueueUrl"]
    return sqs.receive_message(
        QueueUrl=url, MaxNumberOfMessages=10, MessageAttributeNames=["All"]
    ).get("Messages", [])


def test_publish_sends_envelope_with_attributes(sqs):
    publisher = EventPublisher(sqs, QUEUE)

    event = publisher.publish(
        EventType.TICKET_CREATED,
        {"ticket_id": 42, "actor_id": 7, "data": {"title": "VPN down", "priority": "high"}},
    )

    [message] = receive_all(sqs)
    body = json.loads(message["Body"])
    assert body["event_type"] == "TicketCreated"
    assert body["ticket_id"] == 42
    assert body["actor_id"] == 7
    assert body["schema_version"] == 1
    assert body["data"] == {"title": "VPN down", "priority": "high"}
    assert UUID(body["event_id"]) == event.event_id
    assert message["MessageAttributes"]["event_type"]["StringValue"] == "TicketCreated"
    assert TicketEvent.from_message_body(message["Body"]) == event


def test_publish_accepts_event_type_as_string(sqs):
    EventPublisher(sqs, QUEUE).publish("SLABreached", {"ticket_id": 1})

    [message] = receive_all(sqs)
    assert json.loads(message["Body"])["actor_id"] is None


def test_unknown_event_type_is_rejected(sqs):
    with pytest.raises(ValueError):
        EventPublisher(sqs, QUEUE).publish("TicketExploded", {"ticket_id": 1})
    assert receive_all(sqs) == []


def test_payload_with_unknown_top_level_field_is_rejected(sqs):
    with pytest.raises(ValidationError):
        EventPublisher(sqs, QUEUE).publish(EventType.TICKET_CLOSED, {"ticket_id": 1, "oops": 1})


def test_all_event_types_round_trip():
    for event_type in EventType:
        event = TicketEvent(event_type=event_type, ticket_id=5)
        assert TicketEvent.from_message_body(event.to_message_body()) == event


class FlakySQS:
    """Wraps a real (moto) client and makes the first `failures` sends raise `error`."""

    def __init__(self, client, failures, error):
        self._client = client
        self.failures = failures
        self.error = error
        self.send_calls = 0

    def get_queue_url(self, **kwargs):
        return self._client.get_queue_url(**kwargs)

    def send_message(self, **kwargs):
        self.send_calls += 1
        if self.send_calls <= self.failures:
            raise self.error
        return self._client.send_message(**kwargs)


def throttled():
    return ClientError({"Error": {"Code": "ThrottlingException"}}, "SendMessage")


def test_transient_failures_are_retried_with_backoff(sqs):
    flaky = FlakySQS(sqs, failures=2, error=throttled())
    delays = []
    publisher = EventPublisher(flaky, QUEUE, attempts=3, backoff_seconds=0.1, sleep=delays.append)

    publisher.publish(EventType.TICKET_ASSIGNED, {"ticket_id": 3, "data": {"assignee_id": 9}})

    assert flaky.send_calls == 3
    assert delays == [0.1, 0.2]
    assert len(receive_all(sqs)) == 1


def test_connection_errors_are_retried(sqs):
    flaky = FlakySQS(sqs, failures=1, error=EndpointConnectionError(endpoint_url="http://x"))
    publisher = EventPublisher(flaky, QUEUE, sleep=lambda _: None)

    publisher.publish(EventType.COMMENT_ADDED, {"ticket_id": 3})

    assert flaky.send_calls == 2


def test_gives_up_after_all_attempts(sqs):
    flaky = FlakySQS(sqs, failures=99, error=throttled())
    publisher = EventPublisher(flaky, QUEUE, attempts=3, sleep=lambda _: None)

    with pytest.raises(PublishError) as excinfo:
        publisher.publish(EventType.TICKET_RESOLVED, {"ticket_id": 3})

    assert flaky.send_calls == 3
    assert isinstance(excinfo.value.__cause__, ClientError)
    assert receive_all(sqs) == []


def test_permanent_errors_are_not_retried(sqs):
    denied = ClientError({"Error": {"Code": "AccessDenied"}}, "SendMessage")
    flaky = FlakySQS(sqs, failures=99, error=denied)
    publisher = EventPublisher(flaky, QUEUE, attempts=3, sleep=lambda _: None)

    with pytest.raises(PublishError):
        publisher.publish(EventType.TICKET_RESOLVED, {"ticket_id": 3})

    assert flaky.send_calls == 1


def test_missing_queue_raises_publish_error(sqs):
    delays = []
    publisher = EventPublisher(sqs, "no-such-queue", sleep=delays.append)

    with pytest.raises(PublishError):
        publisher.publish(EventType.TICKET_CREATED, {"ticket_id": 1})
    assert delays == []  # a missing queue is permanent, so no retries


# --- SNS fan-out (docs/events.md) ------------------------------------------------------

AI_QUEUE = "ai-events"
AI_EVENT_TYPES = ["TicketCreated", "TicketResolved"]


@pytest.fixture
def fan_out(sqs):
    """The topic and subscriptions from infra/localstack/init-sqs.sh, in moto."""
    sns = boto3.client("sns", region_name="us-west-2")
    topic_arn = sns.create_topic(Name=QUEUE)["TopicArn"]
    sqs.create_queue(QueueName=AI_QUEUE)

    def subscribe(queue_name, attributes):
        url = sqs.get_queue_url(QueueName=queue_name)["QueueUrl"]
        arn = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])
        sns.subscribe(
            TopicArn=topic_arn,
            Protocol="sqs",
            Endpoint=arn["Attributes"]["QueueArn"],
            Attributes={"RawMessageDelivery": "true", **attributes},
        )

    subscribe(QUEUE, {})
    subscribe(AI_QUEUE, {"FilterPolicy": json.dumps({"event_type": AI_EVENT_TYPES})})
    return sns, topic_arn


def test_topic_copies_each_event_to_every_matching_queue(sqs, fan_out):
    sns, topic_arn = fan_out
    publisher = EventPublisher(sqs, QUEUE, sns_client=sns, topic_arn=topic_arn)

    created = publisher.publish(EventType.TICKET_CREATED, {"ticket_id": 5, "actor_id": 2})
    publisher.publish(EventType.COMMENT_ADDED, {"ticket_id": 5})
    publisher.publish(EventType.TICKET_RESOLVED, {"ticket_id": 5})

    # The notification worker's queue gets everything, in the same format as before SNS.
    notifications = receive_all(sqs)
    assert sorted(json.loads(m["Body"])["event_type"] for m in notifications) == [
        "CommentAdded",
        "TicketCreated",
        "TicketResolved",
    ]
    first = next(m for m in notifications if "TicketCreated" in m["Body"])
    assert TicketEvent.from_message_body(first["Body"]) == created
    assert first["MessageAttributes"]["event_type"]["StringValue"] == "TicketCreated"

    # The AI worker's queue only gets the two events it handles.
    ai = receive_all(sqs, AI_QUEUE)
    assert sorted(json.loads(m["Body"])["event_type"] for m in ai) == AI_EVENT_TYPES


def test_sns_failures_are_retried(sqs, fan_out):
    sns, topic_arn = fan_out

    class FlakySNS:
        calls = 0

        def publish(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                raise throttled()
            return sns.publish(**kwargs)

    flaky = FlakySNS()
    publisher = EventPublisher(
        sqs, QUEUE, sns_client=flaky, topic_arn=topic_arn, sleep=lambda _: None
    )

    publisher.publish(EventType.TICKET_CREATED, {"ticket_id": 6})

    assert flaky.calls == 2
    assert len(receive_all(sqs, AI_QUEUE)) == 1


def test_missing_topic_raises_publish_error_without_retries(sqs, fan_out):
    sns, _ = fan_out
    delays = []
    missing = "arn:aws:sns:us-west-2:123456789012:no-such-topic"
    publisher = EventPublisher(sqs, QUEUE, sns_client=sns, topic_arn=missing, sleep=delays.append)

    with pytest.raises(PublishError, match="no-such-topic"):
        publisher.publish(EventType.TICKET_CREATED, {"ticket_id": 1})
    assert delays == []


def test_topic_needs_an_sns_client(sqs):
    with pytest.raises(ValueError):
        EventPublisher(sqs, QUEUE, topic_arn="arn:aws:sns:us-west-2:123456789012:t")


def test_settings_choose_sns_or_sqs(monkeypatch):
    from app.config import Settings
    from app.events import publisher as module

    arn = "arn:aws:sns:us-west-2:000000000000:ticket-events"
    for topic, expected in ((arn, arn), ("", QUEUE)):
        settings = Settings(
            _env_file=None,
            sns_topic_arn=topic,
            sqs_endpoint_url="",
            # Fake keys, so boto3 never looks for real AWS credentials on this machine.
            aws_access_key_id="test",
            aws_secret_access_key="test",
        )
        monkeypatch.setattr(module, "get_settings", lambda s=settings: s)
        module.get_publisher.cache_clear()
        assert module.get_publisher().destination == expected
    module.get_publisher.cache_clear()
