"""External-task worker for Camunda fulfilment and closure tasks."""

import json
import logging
import time
from datetime import UTC, datetime, timedelta
from urllib.request import Request, urlopen

from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.logging_config import configure_logging
from app.models.core import Ticket
from app.services.tickets import audit

logger = logging.getLogger(__name__)


def fetch_and_lock() -> list[dict]:
    settings = get_settings()
    payload = {
        "workerId": settings.camunda_worker_id,
        "maxTasks": 10,
        "usePriority": True,
        "topics": [
            {"topicName": "fulfill_request", "lockDuration": 60000, "variables": ["ticketId"]},
            {"topicName": "close_request", "lockDuration": 60000, "variables": ["ticketId"]},
        ],
    }
    request = Request(
        f"{settings.camunda_url.rstrip('/')}/external-task/fetchAndLock",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def complete(task_id: str, variables: dict | None = None) -> None:
    settings = get_settings()
    payload = {"workerId": settings.camunda_worker_id}
    if variables:
        payload["variables"] = variables
    request = Request(
        f"{settings.camunda_url.rstrip('/')}/external-task/{task_id}/complete",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=10):
        return


def process_once() -> int:
    tasks = fetch_and_lock()
    for task in tasks:
        # The engine returns a locked task's variables under "variables".
        ticket_id = int(task["variables"]["ticketId"]["value"])
        with SessionLocal.begin() as db:
            ticket = db.scalar(select(Ticket).where(Ticket.id == ticket_id))
            if ticket is not None:
                topic = task["topicName"]
                ticket.workflow_status = "fulfilled" if topic == "fulfill_request" else "closed"
        complete(task["id"])
    return len(tasks)


def escalate_overdue_approvals(
    db, now: datetime | None = None, timeout: timedelta = timedelta(hours=24)
) -> int:
    """Move unattended approvals to the escalated state after the configured timeout."""
    current = now or datetime.now(UTC)
    count = 0
    for ticket in db.scalars(select(Ticket).where(Ticket.workflow_status == "awaiting_approval")):
        started = ticket.workflow_started_at
        if started is None:
            continue
        if started.tzinfo is None:
            started = started.replace(tzinfo=UTC)
        if current - started >= timeout:
            ticket.workflow_status = "escalated"
            ticket.status = "escalated"
            audit(db, None, "workflow.escalated", ticket.id, {"reason": "approval_timeout"})
            count += 1
    db.commit()
    return count


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_format)
    while True:
        try:
            count = process_once()
            with SessionLocal() as db:
                escalate_overdue_approvals(db)
            if count == 0:
                time.sleep(2)
        except Exception:
            logger.exception("Camunda worker poll failed")
            time.sleep(5)


if __name__ == "__main__":
    main()
