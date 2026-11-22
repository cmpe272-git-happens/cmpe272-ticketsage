#!/bin/bash
# Nightly Postgres backup to S3, run on the EC2 instance by cron (see infra/aws/README.md).
# Usage: infra/aws/backup-db.sh <backup-bucket-name>
# The bucket keeps backups for 14 days. Restore with:
#   aws s3 cp s3://<bucket>/<file> - | gunzip | docker compose ... exec -T db psql -U ticketsage -d ticketsage
set -euo pipefail

BUCKET="${1:?usage: backup-db.sh <backup-bucket-name>}"
REPO_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
STAMP="$(date -u +%Y-%m-%dT%H%M%SZ)"

cd "$REPO_DIR"
docker compose --env-file .env -f infra/docker-compose.yml -f infra/docker-compose.aws.yml \
  exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  | gzip \
  | aws s3 cp - "s3://${BUCKET}/ticketsage-${STAMP}.sql.gz"

echo "Backed up to s3://${BUCKET}/ticketsage-${STAMP}.sql.gz"
