#!/bin/bash
# Runs inside LocalStack once it is ready (mounted into /etc/localstack/init/ready.d).
# Creates the ticket-events queue and its dead-letter queue. Safe to re-run:
# create-queue returns the existing queue when the attributes match.
set -euo pipefail

QUEUE_NAME="${SQS_QUEUE_NAME:-ticket-events}"
DLQ_NAME="${SQS_DLQ_NAME:-ticket-events-dlq}"
MAX_RECEIVE_COUNT="${SQS_MAX_RECEIVE_COUNT:-3}"

# Keep failed messages for 14 days so they can be inspected and replayed.
awslocal sqs create-queue --queue-name "$DLQ_NAME" \
  --attributes MessageRetentionPeriod=1209600 > /dev/null

DLQ_URL=$(awslocal sqs get-queue-url --queue-name "$DLQ_NAME" --query QueueUrl --output text)
DLQ_ARN=$(awslocal sqs get-queue-attributes --queue-url "$DLQ_URL" \
  --attribute-names QueueArn --query Attributes.QueueArn --output text)

# After MAX_RECEIVE_COUNT failed receives, SQS moves the message to the DLQ.
cat > /tmp/ticket-events-attributes.json <<JSON
{
  "VisibilityTimeout": "30",
  "RedrivePolicy": "{\"deadLetterTargetArn\":\"${DLQ_ARN}\",\"maxReceiveCount\":\"${MAX_RECEIVE_COUNT}\"}"
}
JSON
awslocal sqs create-queue --queue-name "$QUEUE_NAME" \
  --attributes file:///tmp/ticket-events-attributes.json > /dev/null

echo "SQS ready: $QUEUE_NAME (DLQ: $DLQ_NAME after $MAX_RECEIVE_COUNT receives)"
