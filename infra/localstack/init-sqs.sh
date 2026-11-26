#!/bin/bash
# Runs inside LocalStack once it is ready (mounted into /etc/localstack/init/ready.d).
# Creates the event fan-out (same as infra/aws/ticketsage.yaml):
#
#   SNS ticket-events ──▶ SQS ticket-events (all events)          ──▶ notification worker
#                     └─▶ SQS ai-events (TicketCreated, TicketResolved) ──▶ AI worker
#
# Each queue has its own dead-letter queue. Safe to re-run: create-queue, create-topic
# and subscribe return the existing resource when the attributes match.
set -euo pipefail

QUEUE_NAME="${SQS_QUEUE_NAME:-ticket-events}"
AI_QUEUE_NAME="${SQS_AI_QUEUE_NAME:-ai-events}"
TOPIC_NAME="${SNS_TOPIC_NAME:-ticket-events}"
MAX_RECEIVE_COUNT="${SQS_MAX_RECEIVE_COUNT:-3}"

# Creates a queue and its dead-letter queue, then prints the queue's ARN.
create_queue_with_dlq() {
  local name="$1"
  # Keep failed messages for 14 days so they can be inspected and replayed.
  awslocal sqs create-queue --queue-name "${name}-dlq" \
    --attributes MessageRetentionPeriod=1209600 > /dev/null
  local dlq_url dlq_arn
  dlq_url=$(awslocal sqs get-queue-url --queue-name "${name}-dlq" --query QueueUrl --output text)
  dlq_arn=$(awslocal sqs get-queue-attributes --queue-url "$dlq_url" \
    --attribute-names QueueArn --query Attributes.QueueArn --output text)

  # After MAX_RECEIVE_COUNT failed receives, SQS moves the message to the DLQ.
  cat > "/tmp/${name}-attributes.json" <<JSON
{
  "VisibilityTimeout": "30",
  "RedrivePolicy": "{\"deadLetterTargetArn\":\"${dlq_arn}\",\"maxReceiveCount\":\"${MAX_RECEIVE_COUNT}\"}"
}
JSON
  local url
  url=$(awslocal sqs create-queue --queue-name "$name" \
    --attributes "file:///tmp/${name}-attributes.json" --query QueueUrl --output text)
  awslocal sqs get-queue-attributes --queue-url "$url" \
    --attribute-names QueueArn --query Attributes.QueueArn --output text
}

QUEUE_ARN=$(create_queue_with_dlq "$QUEUE_NAME")
AI_QUEUE_ARN=$(create_queue_with_dlq "$AI_QUEUE_NAME")
TOPIC_ARN=$(awslocal sns create-topic --name "$TOPIC_NAME" --query TopicArn --output text)

# Raw message delivery: the queue gets the event JSON and its message attributes exactly
# as published, so consumers read it the same way as a message sent straight to SQS.
awslocal sns subscribe --topic-arn "$TOPIC_ARN" --protocol sqs \
  --notification-endpoint "$QUEUE_ARN" \
  --attributes RawMessageDelivery=true > /dev/null
# The AI worker only handles TicketCreated and TicketResolved, so its subscription filters
# on the event_type message attribute the publisher sets.
cat > /tmp/ai-events-subscription.json <<JSON
{
  "RawMessageDelivery": "true",
  "FilterPolicy": "{\"event_type\": [\"TicketCreated\", \"TicketResolved\"]}"
}
JSON
awslocal sns subscribe --topic-arn "$TOPIC_ARN" --protocol sqs \
  --notification-endpoint "$AI_QUEUE_ARN" \
  --attributes file:///tmp/ai-events-subscription.json > /dev/null

echo "SNS ready: $TOPIC_NAME → $QUEUE_NAME (all events), $AI_QUEUE_NAME (TicketCreated, TicketResolved)"
echo "SQS ready: dead-letter queues after $MAX_RECEIVE_COUNT receives"
