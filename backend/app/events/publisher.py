"""Publish ticket events to SQS with retries.

`publish(event_type, payload)` is the one call the rest of the backend uses. The payload
holds `ticket_id`, optional `actor_id` and `data`; the publisher adds `event_id`,
`schema_version` and `occurred_at`, sends the event to the ticket-events queue, and
retries transient failures with exponential backoff.

Locally the queue lives in LocalStack (SQS_ENDPOINT_URL=http://localstack:4566); on AWS
leave SQS_ENDPOINT_URL empty and boto3 uses the EC2 instance's IAM role.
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
}


class PublishError(RuntimeError):
    """Raised when an event could not be sent to SQS after all attempts."""


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        return code not in _PERMANENT_ERROR_CODES
    if isinstance(exc, NoCredentialsError):
        return False
    return isinstance(exc, BotoCoreError)


def make_sqs_client(settings: Settings) -> Any:
    return boto3.client(
        "sqs",
        region_name=settings.aws_region,
        endpoint_url=settings.sqs_endpoint_url or None,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key or None,
    )


class EventPublisher:
    """Sends TicketEvents to one SQS queue. Create one per process and reuse it."""

    def __init__(
        self,
        sqs_client: Any,
        queue_name: str,
        *,
        attempts: int = 3,
        backoff_seconds: float = 0.2,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if attempts < 1:
            raise ValueError("attempts must be at least 1")
        self._sqs = sqs_client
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

    def publish_event(self, event: TicketEvent) -> str:
        """Send one event and return its SQS MessageId. Raises PublishError on failure."""
        last_error: Exception | None = None
        for attempt in range(1, self._attempts + 1):
            try:
                response = self._sqs.send_message(
                    QueueUrl=self.queue_url,
                    MessageBody=event.to_message_body(),
                    # Lets consumers filter or route without parsing the body.
                    MessageAttributes={
                        "event_type": {"DataType": "String", "StringValue": str(event.event_type)},
                        "schema_version": {
                            "DataType": "Number",
                            "StringValue": str(event.schema_version),
                        },
                    },
                )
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
                logger.info(
                    "Published %s %s for ticket %s (message %s)",
                    event.event_type,
                    event.event_id,
                    event.ticket_id,
                    message_id,
                )
                return message_id

        logger.error("Giving up on %s %s: %s", event.event_type, event.event_id, last_error)
        raise PublishError(
            f"Could not publish {event.event_type} {event.event_id} to {self._queue_name}"
        ) from last_error

    def publish(self, event_type: EventType | str, payload: Mapping[str, Any]) -> TicketEvent:
        """Build an event from `payload` (ticket_id, actor_id, data) and send it."""
        event = TicketEvent(event_type=EventType(event_type), **payload)
        self.publish_event(event)
        return event


@lru_cache
def get_publisher() -> EventPublisher:
    settings = get_settings()
    return EventPublisher(
        make_sqs_client(settings),
        settings.sqs_queue_name,
        attempts=settings.event_publish_attempts,
        backoff_seconds=settings.event_publish_backoff_seconds,
    )


def publish(event_type: EventType | str, payload: Mapping[str, Any]) -> TicketEvent:
    """Publish one ticket event with the app's shared publisher. See docs/events.md."""
    return get_publisher().publish(event_type, payload)
