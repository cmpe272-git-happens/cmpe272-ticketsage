"""RAG: suggest a fix for a ticket from the knowledge base, citing the documents used.

    ticket = mask_pii(build_ticket_text(title, description, ticket_type), names=[...])
    result = suggest_resolution(session, ticket, embedder, get_rag_llm(), role=Role.AGENT)

Steps:
1. Search the KB as ``role`` (the search filters documents the role may not see).
2. Keep the best match of each document: at most MAX_SOURCES, each scoring MIN_SCORE or more.
   If none is left, stop with ``no_relevant_sources`` without calling the LLM.
3. Send the LLM the full text of those documents and the ticket, and ask it to answer only
   from them and list the ids it used.
4. Check the answer: it may only cite documents it was given. Retry once if it's invalid.

Nothing here writes to the database; app.ai.suggestions.save_suggestion() stores the result.
"""

import json
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm.base import LLM, LLMError
from app.ai.schemas import KBSource, Resolution, StatusReason
from app.kb.embeddings import Embedder
from app.kb.search import SearchResult, search_kb
from app.metrics import LLM_CALLS, observe_llm_response
from app.models.kb import KBDocument
from app.pii import MaskedText, mask_pii
from app.taxonomy import AISuggestionStatus, Role

logger = logging.getLogger("app.ai.rag")

PROMPT_VERSION = "rag_v1"  # answers for the support agent (AI panel)
# Answers for employees on the submit form (POST /kb/suggest), written to them directly.
SELF_SERVICE_PROMPT_VERSION = "rag_self_service_v1"
PROMPTS_DIR = Path(__file__).parent / "prompts"
SCHEMA_NAME = "ticket_resolution"
# Documents sent to the LLM, at most.
MAX_SOURCES = 5
# Chunks fetched from the search. Several can come from one document, so fetch more
# than MAX_SOURCES to still end up with enough different documents.
CANDIDATE_CHUNKS = 10
# Lowest similarity for a document to count as relevant. Measured on the eval tickets
# (docs/eval/labeled_tickets.json, MiniLM, 2026-11-23): the ticket with no KB answer scored
# 0.33 at best, the weakest ticket with an answer 0.37. A first filter only: the LLM still
# says when the sources don't answer the ticket.
MIN_SCORE = 0.35
# Calls per ticket: the first answer plus one retry if it isn't valid.
MAX_ATTEMPTS = 2

# Tags that could close a <source> or <ticket> block early and pose as instructions.
_BLOCK_TAG = re.compile(r"</?\s*(?:source|ticket)\b[^>]*>", re.IGNORECASE)
# The labels build_ticket_text() adds; removed for the search query.
_TICKET_LABELS = re.compile(r"^(?:<ticket>|</ticket>|Type: \w+|Description:)$|^Title: ", re.M)


class RagOutput(BaseModel):
    """What the model must return. Checked again here, whatever the provider promised."""

    model_config = ConfigDict(extra="forbid")

    answer: str
    cited_sources: list[str]
    enough_info: bool

    @model_validator(mode="after")
    def _answer_with_sources(self) -> "RagOutput":
        if self.enough_info and not (self.answer.strip() and self.cited_sources):
            raise ValueError("an answer needs text and at least one cited source")
        return self


@dataclass(frozen=True)
class Source:
    """A document sent to the LLM: its best-matching chunk and its full text."""

    doc_id: str
    title: str
    section: str  # heading of the best-matching chunk
    score: float
    body: str

    def to_kb_source(self) -> KBSource:
        return KBSource(
            doc_id=self.doc_id,
            title=self.title,
            section=self.section,
            score=round(min(max(self.score, 0.0), 1.0), 4),
        )


@dataclass(frozen=True)
class RagResult:
    status: AISuggestionStatus  # ready, needs_review (no_relevant_sources) or failed
    status_reason: StatusReason | None
    answer: str | None
    sources: tuple[KBSource, ...]  # the documents the answer cites, best match first
    model: str | None  # None when the LLM wasn't called
    prompt_version: str
    attempts: int
    input_tokens: int
    output_tokens: int
    latency_ms: float

    @property
    def resolution(self) -> Resolution | None:
        """The answer in the API contract's shape, or None if there is no answer."""
        if self.answer is None:
            return None
        return Resolution(answer=self.answer, sources=list(self.sources))


def output_schema() -> dict[str, Any]:
    """JSON schema sent to the provider (strict mode: every field required, no extras)."""
    return {
        "type": "object",
        "properties": {
            "answer": {"type": "string"},
            "cited_sources": {"type": "array", "items": {"type": "string"}},
            "enough_info": {"type": "boolean"},
        },
        "required": ["answer", "cited_sources", "enough_info"],
        "additionalProperties": False,
    }


@cache
def system_prompt(prompt_version: str = PROMPT_VERSION) -> str:
    return (PROMPTS_DIR / f"{prompt_version}.md").read_text(encoding="utf-8").strip()


def search_query(ticket: MaskedText) -> str:
    """The ticket's title and description, without the labels build_ticket_text() adds.

    MIN_SCORE was measured on this form; the labels would raise every score a little.
    """
    return _TICKET_LABELS.sub("", ticket.text).strip()


def pick_sources(results: Sequence[SearchResult]) -> list[SearchResult]:
    """The best chunk of each document, best first: at most MAX_SOURCES, all >= MIN_SCORE."""
    best: dict[str, SearchResult] = {}
    for result in sorted(results, key=lambda r: r.score, reverse=True):
        if result.score >= MIN_SCORE:
            best.setdefault(result.doc_key, result)
    return list(best.values())[:MAX_SOURCES]


def retrieve_sources(
    session: Session, ticket: MaskedText, embedder: Embedder, *, role: Role | str
) -> list[Source]:
    """Search the KB as ``role`` and return the relevant documents with their full text."""
    picked = pick_sources(
        search_kb(session, search_query(ticket), embedder, role=role, k=CANDIDATE_CHUNKS)
    )
    if not picked:
        return []
    bodies = dict(
        session.execute(
            select(KBDocument.doc_key, KBDocument.body).where(
                KBDocument.doc_key.in_([r.doc_key for r in picked])
            )
        ).all()
    )
    return [
        Source(r.doc_key, r.title, r.heading, r.score, bodies.get(r.doc_key, r.content))
        for r in picked
    ]


def build_user_message(ticket: MaskedText, sources: Sequence[Source]) -> MaskedText:
    """Sources first, then the ticket, each in its own block.

    KB text was masked when it was ingested; it goes through mask_pii() again so the
    whole message is MaskedText (the ticket part is already masked, so it doesn't change).
    """
    blocks = [
        f'<source id="{s.doc_id}" title="{_clean(s.title, attribute=True)}">\n'
        f"{_clean(s.body)}\n</source>"
        for s in sources
    ]
    return mask_pii("\n\n".join([*blocks, ticket.text]))


def generate_answer(
    ticket: MaskedText,
    sources: Sequence[Source],
    llm: LLM,
    *,
    prompt_version: str = PROMPT_VERSION,
) -> RagResult:
    """Ask the LLM for a fix that uses only ``sources``. Never raises for LLM problems."""

    def _result(*args, **kwargs) -> RagResult:
        return _make_result(*args, prompt_version=prompt_version, **kwargs)

    if not sources:
        return _result(AISuggestionStatus.NEEDS_REVIEW, StatusReason.NO_RELEVANT_SOURCES)

    by_id = {s.doc_id: s for s in sources}
    user = build_user_message(ticket, sources)
    schema = output_schema()
    usage = _Usage(model=llm.model)

    for attempt in range(1, MAX_ATTEMPTS + 1):
        usage.attempts = attempt
        try:
            response = llm.generate_json(
                system=system_prompt(prompt_version),
                user=user,
                schema=schema,
                schema_name=SCHEMA_NAME,
            )
        except LLMError as exc:
            # The SDK already retried network errors and rate limits; don't retry again.
            logger.warning("RAG answer failed: %s", exc)
            LLM_CALLS.labels("rag", "error").inc()
            return _result(AISuggestionStatus.FAILED, StatusReason.LLM_ERROR, usage=usage)
        usage.add(
            response.model, response.input_tokens, response.output_tokens, response.latency_ms
        )
        observe_llm_response(
            "rag", response.latency_ms, response.input_tokens, response.output_tokens
        )

        try:
            output = RagOutput.model_validate(json.loads(response.text))
            unknown = set(output.cited_sources) - set(by_id)
            if unknown:
                raise ValueError(f"cited {len(unknown)} source(s) it wasn't given")
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            LLM_CALLS.labels("rag", "invalid_output").inc()
            # Log only the error type; the answer may quote the ticket.
            logger.warning(
                "Invalid RAG output (attempt %d of %d): %s",
                attempt,
                MAX_ATTEMPTS,
                type(exc).__name__,
            )
            continue

        LLM_CALLS.labels("rag", "ok").inc()
        if not output.enough_info:
            result = _result(
                AISuggestionStatus.NEEDS_REVIEW, StatusReason.NO_RELEVANT_SOURCES, usage=usage
            )
        else:
            cited = [by_id[doc_id].to_kb_source() for doc_id in dict.fromkeys(output.cited_sources)]
            result = _result(
                AISuggestionStatus.READY, None, output.answer.strip(), cited, usage=usage
            )
        # Counts and ids only; never ticket text or the answer.
        logger.info(
            "RAG %s: %d sources sent, cited %s: model %s, %d+%d tokens, %.0f ms",
            result.status,
            len(sources),
            [s.doc_id for s in result.sources],
            usage.model,
            usage.input_tokens,
            usage.output_tokens,
            usage.latency_ms,
        )
        return result

    return _result(AISuggestionStatus.FAILED, StatusReason.INVALID_AI_OUTPUT, usage=usage)


def suggest_resolution(
    session: Session,
    ticket: MaskedText,
    embedder: Embedder,
    llm: LLM,
    *,
    role: Role | str,
    prompt_version: str = PROMPT_VERSION,
) -> RagResult:
    """Retrieve sources for a masked ticket and generate a cited answer.

    ``role`` is whoever will read the answer: ``agent`` for the AI panel, ``employee``
    for self-service, which then only uses documents for everyone.
    """
    sources = retrieve_sources(session, ticket, embedder, role=role)
    return generate_answer(ticket, sources, llm, prompt_version=prompt_version)


def fake_rag_reply(system: str, user: MaskedText) -> str:
    """Reply used by the fake LLM (LLM_PROVIDER=fake): cites the first source.
    Enough for demos and local runs without a key. Not a real answer."""
    match = re.search(r'<source id="([^"]+)" title="([^"]*)">', user.text)
    if match is None:
        return json.dumps({"answer": "", "cited_sources": [], "enough_info": False})
    doc_id, title = match.groups()
    return json.dumps(
        {
            "answer": f"(Demo answer, no LLM used.) Follow the steps in '{title}'.",
            "cited_sources": [doc_id],
            "enough_info": True,
        }
    )


@dataclass
class _Usage:
    model: str
    attempts: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0

    def add(self, model: str, input_tokens: int, output_tokens: int, latency_ms: float) -> None:
        self.model = model
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.latency_ms += latency_ms


def _clean(text: str, *, attribute: bool = False) -> str:
    """Remove block tags; inside an attribute, also swap double quotes for single ones."""
    text = _BLOCK_TAG.sub("", text)
    return text.replace('"', "'") if attribute else text


def _make_result(
    status: AISuggestionStatus,
    reason: StatusReason | None,
    answer: str | None = None,
    sources: Sequence[KBSource] = (),
    *,
    usage: _Usage | None = None,
    prompt_version: str = PROMPT_VERSION,
) -> RagResult:
    return RagResult(
        status=status,
        status_reason=reason,
        answer=answer,
        sources=tuple(sources),
        model=usage.model if usage else None,
        prompt_version=prompt_version,
        attempts=usage.attempts if usage else 0,
        input_tokens=usage.input_tokens if usage else 0,
        output_tokens=usage.output_tokens if usage else 0,
        latency_ms=usage.latency_ms if usage else 0.0,
    )
