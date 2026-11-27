"""External-task worker for Camunda fulfilment and closure tasks."""

import json
import logging
import time
from urllib.request import Request, urlopen

from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models.core import Ticket

logger = logging.getLogger(__name__)


def fetch_and_lock() -> list[dict]:
    settings = get_settings()
    payload = {
        "workerId": settings.camunda_worker_id,
        "maxTasks": 10,
        "usePriority": True,
        "topics": [
            {"topicName": "fulfill_request", "lockDuration": 60000},
            {"topicName": "close_request", "lockDuration": 60000},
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
        ticket_id = int(task["processVariables"]["ticketId"]["value"])
        with SessionLocal.begin() as db:
            ticket = db.scalar(select(Ticket).where(Ticket.id == ticket_id))
            if ticket is not None:
                topic = task["topicName"]
                ticket.workflow_status = "fulfilled" if topic == "fulfill_request" else "closed"
        complete(task["id"])
    return len(tasks)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            count = process_once()
            if count == 0:
                time.sleep(2)
        except Exception:
            logger.exception("Camunda worker poll failed")
            time.sleep(5)


if __name__ == "__main__":
    main()
