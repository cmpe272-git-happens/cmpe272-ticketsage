#!/usr/bin/env bash
# Update the running TicketSage stack on the EC2 instance to a commit on main.
#
#   infra/aws/deploy.sh [<commit>]      # default: the latest origin/main
#
# Run as ec2-user (not root): the repo, its deploy key and .env belong to that user.
# The GitHub Actions deploy (.github/workflows/deploy.yml) runs this through Session
# Manager after CI passes on main; it also works by hand from a Session Manager shell.
#
# Steps: fast-forward the checkout, rebuild and restart the changed services, wait for
# the backend to be healthy, create any new tables, and re-ingest the KB if kb/ changed.
# It never resets local changes: if someone edited tracked files on the server, the
# fast-forward fails and nothing is deployed.
set -euo pipefail

REPO_DIR="${REPO_DIR:-$HOME/cmpe272-ticketsage}"
BRANCH="${DEPLOY_BRANCH:-main}"
# Same files as the `dc` alias in infra/aws/README.md. Tests override it to run locally.
export COMPOSE_FILE="${COMPOSE_FILE:-infra/docker-compose.yml:infra/docker-compose.aws.yml}"
LOG_DIR="${LOG_DIR:-$HOME/deploy-logs}"
HEALTH_TIMEOUT_SECONDS="${HEALTH_TIMEOUT_SECONDS:-300}"

cd "$REPO_DIR"
mkdir -p "$LOG_DIR"
log_file="$LOG_DIR/deploy-$(date -u +%Y%m%dT%H%M%SZ).log"

compose() { docker compose --env-file .env "$@"; }
step() { echo "==> $(date -u +%H:%M:%S) $*"; }

step "Fetching $BRANCH"
git fetch --quiet origin "$BRANCH"
target="${1:-$(git rev-parse FETCH_HEAD)}"
target="$(git rev-parse --verify --quiet "$target^{commit}")" || {
  echo "Unknown commit: ${1:-}" >&2
  exit 1
}
if ! git merge-base --is-ancestor "$target" FETCH_HEAD; then
  echo "$target is not on origin/$BRANCH; refusing to deploy it." >&2
  exit 1
fi

before="$(git rev-parse HEAD)"
if git merge-base --is-ancestor "$target" "$before"; then
  # A newer commit is already deployed (deploys can finish out of order); don't go back.
  step "Already at $(git rev-parse --short "$before"), which includes $(git rev-parse --short "$target")"
  target="$before"
else
  git merge --ff-only --quiet "$target"
fi
step "Deploying $(git rev-parse --short "$before") -> $(git rev-parse --short "$target")"
git log --oneline --no-decorate "$before..$target" | head -20

# The build output is long; keep it in a file and show its end only if it fails.
step "Building and restarting changed services (log: $log_file)"
if ! compose up -d --build --remove-orphans >"$log_file" 2>&1; then
  tail -n 60 "$log_file"
  echo "docker compose up failed; the services that were running keep running." >&2
  exit 1
fi

step "Waiting for the backend to be healthy"
deadline=$((SECONDS + HEALTH_TIMEOUT_SECONDS))
state=""
while ((SECONDS < deadline)); do
  container="$(compose ps -q backend)"
  state="$(docker inspect -f '{{.State.Health.Status}}' "$container" 2>/dev/null || true)"
  [[ "$state" == "healthy" ]] && break
  sleep 5
done
if [[ "$state" != "healthy" ]]; then
  compose ps
  compose logs --tail 50 backend
  echo "Backend is not healthy after ${HEALTH_TIMEOUT_SECONDS}s (state: ${state:-none})." >&2
  exit 1
fi

# The AWS database was built with create_all, not Alembic (it has no alembic_version), so
# `alembic upgrade head` would fail there. seed.py runs create_all, which adds new tables
# (not new columns on existing ones), and only inserts base data that is missing.
step "Creating any new tables"
compose exec -T backend python seed.py

# create_all does not add columns to existing tables, so columns that migrations add to
# existing tables are added here by hand (idempotent). Keep this in step with
# backend/migrations/versions when a migration uses op.add_column.
step "Adding any new columns"
compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
-- 0006_workflow_fields
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS workflow_status varchar(30) NOT NULL DEFAULT 'not_required';
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS workflow_instance_id varchar(100);
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS workflow_started_at timestamptz;
-- 0010_triage_sla
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS triage_due_at timestamptz;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS triage_warning_sent boolean NOT NULL DEFAULT false;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS triage_breached boolean NOT NULL DEFAULT false;
SQL

if [[ "$before" != "$target" ]] && ! git diff --quiet "$before" "$target" -- kb/; then
  step "kb/ changed; re-ingesting the knowledge base"
  compose exec -T backend python -m app.kb.ingest --create-tables --prune
fi

compose ps --format 'table {{.Service}}\t{{.Status}}'
# Old images from earlier builds fill the 30 GB disk over a few deploys.
docker image prune -f >/dev/null
step "Deployed $(git rev-parse --short HEAD)"
