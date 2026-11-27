from pathlib import Path

import pytest
from pydantic import ValidationError

from app.api.schemas import ApprovalRequest


def test_approval_request_accepts_only_approve_or_reject():
    assert (
        ApprovalRequest(decision="approve", note="Manager approved access").decision == "approve"
    )
    assert (
        ApprovalRequest(
            decision="reject", note="Missing business justification"
        ).decision
        == "reject"
    )
    with pytest.raises(ValidationError):
        ApprovalRequest(decision="pending", note="not a decision")


def test_approval_bpmn_contains_approval_rejection_and_external_tasks():
    bpmn = Path(__file__).resolve().parents[2] / "workflows" / "ticketsage-approval.bpmn"
    source = bpmn.read_text(encoding="utf-8")
    assert "managerApproval" in source
    assert "${approved == true}" in source
    assert "${approved == false}" in source
    assert "fulfill_request" in source
    assert "close_request" in source
