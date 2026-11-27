"""Small Camunda REST client for service-request approvals."""

import json
import logging
from collections.abc import Mapping
from urllib.error import URLError
from urllib.request import Request, urlopen

from app.config import get_settings

logger = logging.getLogger(__name__)


class CamundaUnavailable(RuntimeError):
    """Camunda could not be reached or returned an unexpected response."""


def _request(method: str, path: str, payload: Mapping | None = None) -> object:
    settings = get_settings()
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(
        f"{settings.camunda_url.rstrip('/')}/{path.lstrip('/')}",
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method=method,
    )
    try:
        with urlopen(request, timeout=5) as response:
            body = response.read()
            # Completing a task answers 204 No Content.
            return json.loads(body) if body else {}
    except (OSError, URLError, json.JSONDecodeError) as exc:
        raise CamundaUnavailable(str(exc)) from exc


def start_approval(ticket_id: int, ticket_number: str) -> str:
    """Start the approval process and return its Camunda instance id."""
    result = _request(
        "POST",
        f"process-definition/key/{get_settings().camunda_process_key}/start",
        {
            "variables": {
                "ticketId": {"value": ticket_id, "type": "Integer"},
                "ticketNumber": {"value": ticket_number, "type": "String"},
            }
        },
    )
    if not isinstance(result, dict) or not result.get("id"):
        raise CamundaUnavailable("Camunda did not return a process instance id")
    return str(result["id"])


def approval_task(instance_id: str) -> dict | None:
    tasks = _request(
        "GET", f"task?processInstanceId={instance_id}&taskDefinitionKey=managerApproval"
    )
    return tasks[0] if isinstance(tasks, list) and tasks else None


def complete_approval(instance_id: str, approved: bool, note: str) -> None:
    task = approval_task(instance_id)
    if task is None:
        raise CamundaUnavailable("No pending manager approval task exists")
    _request(
        "POST",
        f"task/{task['id']}/complete",
        {
            "variables": {
                "approved": {"value": approved, "type": "Boolean"},
                "approvalNote": {"value": note, "type": "String"},
            }
        },
    )
