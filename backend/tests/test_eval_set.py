"""The evaluation files in docs/eval/ are well formed and use only allowed values."""

import json
from collections import Counter
from pathlib import Path

import pytest

from app.kb.chunking import load_kb
from app.taxonomy import SUPPORT_GROUPS, TicketCategory, TicketPriority, TicketType

REPO = Path(__file__).resolve().parents[2]
EVAL_DIR = REPO / "docs" / "eval"
TAGS = {"demo", "ambiguous", "vague", "injection", "pii", "no_kb_answer"}
TICKET_FIELDS = {
    "id",
    "type",
    "title",
    "description",
    "category",
    "priority",
    "support_group",
    "expected_sources",
    "tags",
}
OPTIONAL_FIELDS = {"also_acceptable", "note"}
ALLOWED = {
    "category": {c.value for c in TicketCategory},
    "priority": {p.value for p in TicketPriority},
    "support_group": set(SUPPORT_GROUPS),
}


@pytest.fixture(scope="module")
def tickets() -> list[dict]:
    return json.loads((EVAL_DIR / "labeled_tickets.json").read_text(encoding="utf-8"))["tickets"]


@pytest.fixture(scope="module")
def kb_docs() -> dict[str, str]:
    """KB document id -> audience."""
    return {doc.doc_id: doc.audience for doc in load_kb(REPO / "kb")}


def test_thirty_tickets_with_unique_sequential_ids(tickets: list[dict]) -> None:
    assert [t["id"] for t in tickets] == [f"EV-{i:04d}" for i in range(1, 31)]


def test_fields_and_values_are_allowed(tickets: list[dict]) -> None:
    for t in tickets:
        assert TICKET_FIELDS <= set(t) <= TICKET_FIELDS | OPTIONAL_FIELDS, t["id"]
        assert t["type"] in {k.value for k in TicketType}, t["id"]
        for field, allowed in ALLOWED.items():
            assert t[field] in allowed, (t["id"], field)
        assert set(t["tags"]) <= TAGS, t["id"]
        assert t["title"].strip() and len(t["description"]) >= 10, t["id"]
        for field, values in t.get("also_acceptable", {}).items():
            assert set(values) <= ALLOWED[field] - {t[field]}, (t["id"], field)


def test_every_label_value_is_covered(tickets: list[dict]) -> None:
    for field, allowed in ALLOWED.items():
        assert set(Counter(t[field] for t in tickets)) == allowed, field
    assert {t["type"] for t in tickets} == {k.value for k in TicketType}


def test_expected_sources_exist(tickets: list[dict], kb_docs: dict[str, str]) -> None:
    for t in tickets:
        sources = t["expected_sources"]
        assert len(sources) == len(set(sources)), t["id"]
        assert set(sources) <= set(kb_docs), t["id"]
        assert bool(sources) != ("no_kb_answer" in t["tags"] or "vague" in t["tags"]), t["id"]


def test_tickets_are_not_copied_from_resolved_tickets(tickets: list[dict]) -> None:
    resolved = json.loads((REPO / "kb" / "resolved_tickets.json").read_text(encoding="utf-8"))
    resolved_text = {(r["title"].lower(), r["description"].lower()) for r in resolved}
    for t in tickets:
        assert (t["title"].lower(), t["description"].lower()) not in resolved_text, t["id"]


def test_retrieval_questions_point_to_visible_docs(kb_docs: dict[str, str]) -> None:
    data = json.loads((EVAL_DIR / "retrieval_questions.json").read_text(encoding="utf-8"))
    for q in data["questions"]:
        assert q["expected_doc"] in kb_docs, q["question"]
        # Employees only see "everyone" documents.
        if q["role"] == "employee":
            assert kb_docs[q["expected_doc"]] == "everyone", q["question"]


# --- Hold-out tickets (docs/eval/holdout_tickets.json) --------------------------------------


@pytest.fixture(scope="module")
def holdout() -> list[dict]:
    return json.loads((EVAL_DIR / "holdout_tickets.json").read_text(encoding="utf-8"))["tickets"]


def test_holdout_ids_are_unique_and_separate(holdout: list[dict]) -> None:
    ids = [t["id"] for t in holdout]
    assert len(ids) == len(set(ids)) and all(i.startswith("HO-") for i in ids)


def test_holdout_fields_and_sources_are_valid(holdout: list[dict], kb_docs: dict[str, str]) -> None:
    test_fields_and_values_are_allowed(holdout)
    test_expected_sources_exist(holdout, kb_docs)


def test_holdout_is_new_material(holdout: list[dict], tickets: list[dict]) -> None:
    # Not copies of the eval set or of resolved tickets, or it would not be a fair check.
    eval_titles = {t["title"].lower() for t in tickets}
    assert not {t["title"].lower() for t in holdout} & eval_titles
    test_tickets_are_not_copied_from_resolved_tickets(holdout)
