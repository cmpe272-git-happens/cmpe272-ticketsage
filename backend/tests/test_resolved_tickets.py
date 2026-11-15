import json
import re
from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.kb.chunking import chunk_document, load_kb
from app.kb.resolved_tickets import ResolvedTicket, load_resolved_tickets
from app.taxonomy import TicketCategory, TicketPriority, TicketType

REPO_KB_DIR = Path(__file__).resolve().parents[2] / "kb"
REPO_TICKETS = REPO_KB_DIR / "resolved_tickets.json"

TICKET = {
    "id": "RT-9001",
    "type": "incident",
    "title": "VPN fails after password change",
    "description": "Changed my password and the VPN says authentication failed.",
    "resolution": "Signed out of the VPN app and signed in again with the new password.",
    "category": "network",
    "priority": "high",
    "support_group": "Network Ops",
    "kb_refs": ["KB-0001"],
    "resolved_in_hours": 1.5,
}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b")


def test_valid_ticket_is_accepted():
    ticket = ResolvedTicket.model_validate(TICKET)
    assert ticket.audience == "agents"


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"id": "KB-0001"}, "id"),
        ({"id": "FB-0001"}, "id"),
        ({"type": "service_request"}, "type"),
        ({"category": "finance"}, "category"),
        ({"priority": "urgent"}, "priority"),
        ({"support_group": "Network-Ops"}, "unknown support_group"),
        ({"kb_refs": ["0001"]}, "kb_refs"),
        ({"description": "short"}, "description"),
        ({"resolved_in_hours": 0}, "resolved_in_hours"),
        ({"audience": "everyone"}, "audience"),
        ({"assignee": "someone"}, "assignee"),
    ],
)
def test_invalid_ticket_is_rejected(changes, error):
    with pytest.raises(ValidationError, match=error):
        ResolvedTicket.model_validate({**TICKET, **changes})


def test_ticket_becomes_one_agents_only_chunk():
    doc = ResolvedTicket.model_validate(TICKET).to_document()

    assert doc.source_type == "resolved_ticket"
    assert doc.audience == "agents"
    [chunk] = chunk_document(doc)
    assert chunk.content.startswith("VPN fails after password change.\n## Resolved ticket")
    assert "Problem: Changed my password" in chunk.content
    assert "Resolution: Signed out" in chunk.content


def test_missing_file_means_no_tickets(tmp_path):
    assert load_resolved_tickets(tmp_path / "resolved_tickets.json") == []


def test_invalid_json_is_rejected(tmp_path):
    path = tmp_path / "resolved_tickets.json"
    path.write_text("[{not json")
    with pytest.raises(ValueError, match="not valid JSON"):
        load_resolved_tickets(path)


def test_duplicate_ids_are_rejected(tmp_path):
    path = tmp_path / "resolved_tickets.json"
    path.write_text(json.dumps([TICKET, TICKET]))
    with pytest.raises(ValueError, match="duplicate id RT-9001"):
        load_resolved_tickets(path)


repo_file = pytest.mark.skipif(not REPO_TICKETS.is_file(), reason="no kb/resolved_tickets.json")


@repo_file
def test_repo_tickets_load_and_cover_the_service_desk():
    tickets = load_resolved_tickets(REPO_TICKETS)

    assert len(tickets) >= 100
    categories = Counter(t.category for t in tickets)
    for category in TicketCategory:
        assert categories[category] >= 5, f"only {categories[category]} {category} tickets"
    assert {t.type for t in tickets} == set(TicketType)
    assert {t.priority for t in tickets} == set(TicketPriority)


@repo_file
def test_repo_tickets_only_reference_existing_kb_docs():
    kb_ids = {doc.doc_id for doc in load_kb(REPO_KB_DIR)}
    for ticket in load_resolved_tickets(REPO_TICKETS):
        unknown = set(ticket.kb_refs) - kb_ids
        assert not unknown, f"{ticket.id} references unknown KB docs {sorted(unknown)}"


@repo_file
def test_repo_tickets_cover_the_demo_scenarios():
    titles = [t.title.lower() for t in load_resolved_tickets(REPO_TICKETS)]
    assert sum("vpn" in t for t in titles) >= 3
    assert sum("salesforce" in t for t in titles) >= 3


@repo_file
def test_repo_tickets_contain_no_obvious_personal_data():
    for ticket in load_resolved_tickets(REPO_TICKETS):
        text = f"{ticket.title} {ticket.description} {ticket.resolution}"
        assert not EMAIL.search(text), f"{ticket.id} contains an email address"
        assert not PHONE.search(text), f"{ticket.id} contains a phone number"
