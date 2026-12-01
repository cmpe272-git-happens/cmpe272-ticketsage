"""Publish ticket events with retries: to the SNS topic (fan-out), or straight to SQS.

`publish(event_type, payload)` is the one call the rest of the backend uses. The payload
holds `ticket_id`, optional `actor_id` and `data`; the publisher adds `event_id`,
`schema_version` and `occurred_at`, sends the event, and retries transient failures with
exponential backoff.

Where events go (docs/events.md):
- SNS_TOPIC_ARN set: published once to the ticket-events SNS topic, which copies it to
  every subscribed queue (ticket-events for notifications, ai-events for the AI worker).
- SNS_TOPIC_ARN empty: sent straight to the ticket-events SQS queue, as before SNS.

Locally SNS and SQS live in LocalStack (SQS_ENDPOINT_URL=http://localstack:4566 is used
for both); on AWS leave SQS_ENDPOINT_URL empty and boto3 uses the EC2 instance's IAM role.
"""

import logging
import time
from collections.abc import Callable, Mapping
from functools import lru_cache
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError

from app.config import Settings, get_settings
from app.events.schemas import EventType, TicketEvent
from app.metrics import EVENTS_PUBLISHED

logger = logging.getLogger(__name__)

# AWS error codes that will not go away by retrying.
_PERMANENT_ERROR_CODES = {
    "AWS.SimpleQueueService.NonExistentQueue",
    "QueueDoesNotExist",
    "InvalidParameterValue",
    "InvalidMessageContents",
    "AccessDenied",
    "AccessDeniedException",
    "UnrecognizedClientException",
    "InvalidClientTokenId",
    # SNS
    "NotFound",
    "InvalidParameter",
    "AuthorizationError",
}


class PublishError(RuntimeError):
    """Raised when an event could not be sent to SNS or SQS after all attempts."""


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        return code not in _PERMANENT_ERROR_CODES
    if isinstance(exc, NoCredentialsError):
        return False
    return isinstance(exc, BotoCoreError)


def _make_client(service: str, settings: Settings) -> Any:
    return boto3.client(
        service,
        region_name=settings.aws_region,
        # LocalStack serves SNS and SQS on the same endpoint.
        endpoint_url=settings.sqs_endpoint_url or None,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key or None,
    )


def make_sqs_client(settings: Settings) -> Any:
    return _make_client("sqs", settings)


def make_sns_client(settings: Settings) -> Any:
    return _make_client("sns", settings)


def _attributes(event: TicketEvent) -> dict[str, dict[str, str]]:
    """Lets consumers filter or route without parsing the body. SNS copies these to each
    queue (raw message delivery), and the ai-events subscription filters on event_type."""
    return {
        "event_type": {"DataType": "String", "StringValue": str(event.event_type)},
        "schema_version": {"DataType": "Number", "StringValue": str(event.schema_version)},
    }


class EventPublisher:
    """Sends TicketEvents to an SNS topic or one SQS queue. Create one per process and reuse it.

    Pass ``sns_client`` and ``topic_arn`` to publish to the topic; otherwise events go
    straight to the ``queue_name`` queue.
    """

    def __init__(
        self,
        sqs_client: Any,
        queue_name: str,
        *,
        sns_client: Any = None,
        topic_arn: str = "",
        attempts: int = 3,
        backoff_seconds: float = 0.2,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if attempts < 1:
            raise ValueError("attempts must be at least 1")
        if topic_arn and sns_client is None:
            raise ValueError("topic_arn needs an sns_client")
        self._sqs = sqs_client
        self._sns = sns_client
        self._topic_arn = topic_arn
        self._queue_name = queue_name
        self._queue_url: str | None = None
        self._attempts = attempts
        self._backoff = backoff_seconds
        self._sleep = sleep

    @property
    def queue_url(self) -> str:
        if self._queue_url is None:
            self._queue_url = self._sqs.get_queue_url(QueueName=self._queue_name)["QueueUrl"]
        return self._queue_url

    @property
    def destination(self) -> str:
        """Where events go, for logs and errors."""
        return self._topic_arn or self._queue_name

    def _send(self, event: TicketEvent) -> dict[str, Any]:
        if self._topic_arn:
            return self._sns.publish(
                TopicArn=self._topic_arn,
                Message=event.to_message_body(),
                MessageAttributes=_attributes(event),
            )
        return self._sqs.send_message(
            QueueUrl=self.queue_url,
            MessageBody=event.to_message_body(),
            MessageAttributes=_attributes(event),
        )

    def publish_event(self, event: TicketEvent) -> str:
        """Send one event and return its SNS or SQS MessageId. Raises PublishError on failure."""
        last_error: Exception | None = None
        for attempt in range(1, self._attempts + 1):
            try:
                response = self._send(event)
            except (BotoCoreError, ClientError) as exc:
                last_error = exc
                if not _is_retryable(exc) or attempt == self._attempts:
                    break
                delay = self._backoff * 2 ** (attempt - 1)
                logger.warning(
                    "Publishing %s %s failed (attempt %d/%d), retrying in %.2fs: %s",
                    event.event_type,
                    event.event_id,
                    attempt,
                    self._attempts,
                    delay,
                    exc,
                )
                self._sleep(delay)
            else:
                message_id = response["MessageId"]
                EVENTS_PUBLISHED.labels(event.event_type.value, "sent").inc()
                logger.info(
                    "Published %s %s for ticket %s to %s (message %s)",
                    event.event_type,
                    event.event_id,
                    event.ticket_id,
                    self.destination,
                    message_id,
                )
                return message_id

        logger.error("Giving up on %s %s: %s", event.event_type, event.event_id, last_error)
        EVENTS_PUBLISHED.labels(event.event_type.value, "failed").inc()
        raise PublishError(
            f"Could not publish {event.event_type} {event.event_id} to {self.destination}"
        ) from last_error

    def publish(self, event_type: EventType | str, payload: Mapping[str, Any]) -> TicketEvent:
        """Build an event from `payload` (ticket_id, actor_id, data) and send it."""
        event = TicketEvent(event_type=EventType(event_type), **payload)
        self.publish_event(event)
        return event


@lru_cache
def get_publisher() -> EventPublisher:
    settings = get_settings()
    topic_arn = settings.sns_topic_arn.strip()
    return EventPublisher(
        make_sqs_client(settings),
        settings.sqs_queue_name,
        sns_client=make_sns_client(settings) if topic_arn else None,
        topic_arn=topic_arn,
        attempts=settings.event_publish_attempts,
        backoff_seconds=settings.event_publish_backoff_seconds,
    )


def publish(event_type: EventType | str, payload: Mapping[str, Any]) -> TicketEvent:
    """Publish one ticket event with the app's shared publisher. See docs/events.md."""
    return get_publisher().publish(event_type, payload)
