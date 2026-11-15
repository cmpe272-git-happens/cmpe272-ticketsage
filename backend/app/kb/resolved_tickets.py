"""Load past resolved tickets (kb/resolved_tickets.json) as knowledge-base documents.

Each resolved ticket becomes one agents-only KB document with a single chunk
("Problem" and "Resolution" together), so the AI can cite similar past tickets.

Ticket ids from this file start with ``RT-``. The Week 4 feedback loop will add
resolved tickets with a different prefix, so ``--prune`` never removes those.
"""

import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, field_validator

from app.kb.chunking import ParsedDocument
from app.taxonomy import SUPPORT_GROUPS, TicketCategory, TicketPriority, TicketType

RESOLVED_TICKETS_FILE = "resolved_tickets.json"
FILE_TICKET_PREFIX = "RT-"

ShortText = Annotated[str, Field(min_length=10, max_length=200)]
LongText = Annotated[str, Field(min_length=20, max_length=800)]


class ResolvedTicket(BaseModel):
    """One past ticket: what the user reported and how an agent fixed it."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^RT-\d{4}$")
    type: TicketType
    title: ShortText
    description: LongText = Field(description="What the user wrote, in their words")
    resolution: LongText = Field(description="What the agent did to fix it")
    category: TicketCategory
    priority: TicketPriority
    support_group: str
    kb_refs: list[Annotated[str, Field(pattern=r"^KB-\d{4}$")]] = Field(default_factory=list)
    resolved_in_hours: float = Field(gt=0, le=24 * 14)
    audience: Literal["agents"] = "agents"

    @field_validator("support_group")
    @classmethod
    def _known_support_group(cls, value: str) -> str:
        if value not in SUPPORT_GROUPS:
            raise ValueError(f"unknown support_group {value!r}; expected one of {SUPPORT_GROUPS}")
        return value

    def to_document(self) -> ParsedDocument:
        """Convert to a KB document whose body is one ``##`` section, so one chunk."""
        body = f"## Resolved ticket\nProblem: {self.description}\nResolution: {self.resolution}"
        return ParsedDocument(
            doc_id=self.id,
            title=self.title,
            source_type="resolved_ticket",
            category=self.category.value,
            support_group=self.support_group,
            keywords=(),
            body=body,
            audience=self.audience,
        )


_TICKET_LIST = TypeAdapter(list[ResolvedTicket])


def load_resolved_tickets(path: Path) -> list[ResolvedTicket]:
    """Read and validate the resolved tickets file. A missing file means no tickets.

    Raises:
        ValueError: if the file isn't valid JSON, a ticket is invalid, or two tickets
            share an id.
    """
    if not path.is_file():
        return []
    try:
        tickets = _TICKET_LIST.validate_python(json.loads(path.read_text(encoding="utf-8")))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: not valid JSON ({exc})") from exc
    except ValidationError as exc:
        raise ValueError(f"{path}: {exc}") from exc

    seen: set[str] = set()
    for ticket in tickets:
        if ticket.id in seen:
            raise ValueError(f"{path}: duplicate id {ticket.id}")
        seen.add(ticket.id)
    return tickets
