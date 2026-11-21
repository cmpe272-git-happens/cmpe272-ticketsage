"""The AI contract: docs/ai-api.md examples, Pydantic models and frontend values must agree."""

import json
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.ai import schemas
from app.taxonomy import Role, TicketCategory, TicketPriority, TicketType

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_DOC = REPO_ROOT / "docs" / "ai-api.md"
FRONTEND_TYPES = REPO_ROOT / "frontend" / "src" / "api" / "types.ts"

EXAMPLE_PATTERN = re.compile(r"<!-- example: (\w+) -->\s*```json\n(.*?)```", re.DOTALL)

READY = {
    "id": 1,
    "ticket_id": 2,
    "status": "ready",
    "classification": {
        "category": "network",
        "priority": "high",
        "support_group": {"id": 1, "name": "Network Ops"},
        "confidence": 0.9,
    },
    "created_at": "2026-11-12T18:00:00Z",
}


def contract_examples() -> list[tuple[str, str]]:
    if not CONTRACT_DOC.is_file():
        return []
    return EXAMPLE_PATTERN.findall(CONTRACT_DOC.read_text(encoding="utf-8"))


def frontend_union(type_name: str) -> list[str]:
    source = FRONTEND_TYPES.read_text(encoding="utf-8")
    match = re.search(rf"export type {type_name} =(.*?)(?:\n\n|\nexport )", source, re.DOTALL)
    assert match, f"{type_name} not found in {FRONTEND_TYPES}"
    return re.findall(r"'([a-z_]+)'", match.group(1))


def test_contract_doc_has_examples():
    names = {name for name, _ in contract_examples()}
    assert {"AISuggestion", "AcceptRequest", "OverrideRequest", "SelfServiceAnswer"} <= names


@pytest.mark.parametrize(("model_name", "example"), contract_examples())
def test_contract_doc_examples_match_models(model_name, example):
    model = getattr(schemas, model_name)
    model.model_validate(json.loads(example))


@pytest.mark.skipif(not FRONTEND_TYPES.is_file(), reason="frontend types not available")
@pytest.mark.parametrize(
    ("enum", "type_name"),
    [
        (TicketCategory, "TicketCategory"),
        (TicketPriority, "TicketPriority"),
        (TicketType, "TicketType"),
        (Role, "Role"),
    ],
)
def test_shared_values_match_frontend(enum, type_name):
    assert [member.value for member in enum] == frontend_union(type_name)


def test_ready_suggestion_is_valid():
    assert schemas.AISuggestion.model_validate(READY).status == "ready"


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"classification": None}, "classification is required"),
        ({"status": "pending"}, "has no results"),
        ({"status": "needs_review"}, "needs a status_reason"),
        ({"status": "needs_review", "status_reason": "timed_out"}, "needs a status_reason"),
        ({"status_reason": "low_confidence"}, "must be empty"),
        ({"decision": "accepted"}, "must be set together"),
        ({"classification": {**READY["classification"], "category": "finance"}}, "category"),
        ({"classification": {**READY["classification"], "confidence": 1.5}}, "confidence"),
        ({"unexpected": "field"}, "unexpected"),
    ],
)
def test_inconsistent_suggestion_is_rejected(changes, error):
    with pytest.raises(ValidationError, match=error):
        schemas.AISuggestion.model_validate({**READY, **changes})


def test_failed_suggestion_needs_failure_reason():
    failed = {
        "id": 1,
        "ticket_id": 2,
        "status": "failed",
        "status_reason": "llm_error",
        "created_at": "2026-11-12T18:00:00Z",
    }
    schemas.AISuggestion.model_validate(failed)
    with pytest.raises(ValidationError, match="needs a status_reason"):
        schemas.AISuggestion.model_validate({**failed, "status_reason": "low_confidence"})


def test_sources_list_each_document_once():
    source = {"doc_id": "KB-0001", "title": "VPN", "section": "Fix", "score": 0.7}
    with pytest.raises(ValidationError, match="only once"):
        schemas.Resolution.model_validate({"answer": "x", "sources": [source, source]})


@pytest.mark.parametrize("text", ["too short", "x" * 2001])
def test_self_service_text_length_is_limited(text):
    with pytest.raises(ValidationError):
        schemas.SelfServiceRequest.model_validate({"text": text})


def test_self_service_without_answer_needs_reason():
    with pytest.raises(ValidationError, match="status_reason is required"):
        schemas.SelfServiceAnswer.model_validate({"answer": None, "sources": []})


def test_override_note_is_limited():
    request = {
        "suggestion_id": 1,
        "category": "access",
        "priority": "low",
        "support_group_id": 1,
        "note": "x" * 501,
    }
    with pytest.raises(ValidationError):
        schemas.OverrideRequest.model_validate(request)
