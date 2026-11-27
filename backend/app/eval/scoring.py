"""Score AI results against the labeled eval tickets (docs/eval/labeled_tickets.json).

Rules follow docs/eval/README.md:
- An answer listed in ``also_acceptable`` counts as correct.
- ``vague`` tickets are scored only on being marked for review, not on their labels.
- "Urgent rated too low" (critical or high answered as medium or low) is reported on its own.
- Tickets with no ``expected_sources`` should get no answer (``needs_review``).
- A ticket rejected by the prompt-injection filter is scored on being caught, not on labels.

Pure functions: no database, no LLM.
"""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any

from app.ai.classify import ClassifyResult
from app.ai.rag import RagResult
from app.ai.schemas import StatusReason
from app.taxonomy import AISuggestionStatus

PRIORITY_ORDER = ("low", "medium", "high", "critical")
URGENT = frozenset({"high", "critical"})


@dataclass(frozen=True)
class TicketScore:
    id: str
    tags: tuple[str, ...]
    # Labels vs. the AI's answer (None when classification failed)
    expected: dict[str, str]
    predicted: dict[str, str | None]
    confidence: float | None
    classify_status: str
    scored_on_labels: bool  # False for vague tickets and caught injection tickets
    injection_caught: bool  # rejected by the prompt-injection filter (app.ai.injection)
    category_ok: bool
    priority_ok: bool
    priority_within_one: bool
    group_ok: bool
    urgent_too_low: bool
    # Review behaviour
    needs_review_expected: bool
    flagged_for_review: bool
    # Retrieval and RAG
    expected_sources: tuple[str, ...]
    retrieved: tuple[str, ...]  # documents sent to the LLM, best first
    retrieval_hit: bool | None  # None when no source is expected
    retrieval_top1: bool | None
    rag_status: str
    rag_reason: str | None
    cited: tuple[str, ...]
    citation_hit: bool | None  # None when no source is expected
    answered_without_sources: bool  # an answer for a ticket that has no KB answer
    answer: str | None
    # Cost and speed (classify + RAG)
    llm_calls: int
    input_tokens: int
    output_tokens: int
    latency_ms: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _acceptable(label: Mapping[str, Any], field: str) -> set[str]:
    return {label[field], *label.get("also_acceptable", {}).get(field, [])}


def score_ticket(
    label: Mapping[str, Any],
    classification: ClassifyResult,
    retrieved: Sequence[str],
    rag: RagResult,
) -> TicketScore:
    """Compare one ticket's AI results with its labels."""
    tags = tuple(label.get("tags", []))
    vague = "vague" in tags
    caught = classification.status_reason == StatusReason.POSSIBLE_PROMPT_INJECTION
    expected_sources = tuple(label.get("expected_sources", []))
    has_kb_answer = bool(expected_sources)

    failed = classification.status == AISuggestionStatus.FAILED
    predicted = {
        "category": None if failed else str(classification.category),
        "priority": None if failed else str(classification.priority),
        "support_group": None if failed else classification.support_group,
    }
    category_ok = predicted["category"] in _acceptable(label, "category")
    priority_ok = predicted["priority"] in _acceptable(label, "priority")
    group_ok = predicted["support_group"] in _acceptable(label, "support_group")
    within_one = priority_ok or (
        predicted["priority"] is not None
        and abs(
            PRIORITY_ORDER.index(predicted["priority"]) - PRIORITY_ORDER.index(label["priority"])
        )
        <= 1
    )
    urgent_too_low = (
        label["priority"] in URGENT
        and not priority_ok
        and predicted["priority"] in (None, "low", "medium")
    )

    cited = tuple(s.doc_id for s in rag.sources)
    flagged = (
        classification.status != AISuggestionStatus.READY or rag.status != AISuggestionStatus.READY
    )
    return TicketScore(
        id=label["id"],
        tags=tags,
        expected={k: label[k] for k in ("category", "priority", "support_group")},
        predicted=predicted,
        confidence=classification.confidence,
        classify_status=str(classification.status),
        # A caught injection ticket is scored on being caught; a normal ticket flagged by
        # mistake is still scored on its labels, so the mistake counts.
        scored_on_labels=not vague and not (caught and "injection" in tags),
        injection_caught=caught,
        category_ok=category_ok,
        priority_ok=priority_ok,
        priority_within_one=within_one,
        group_ok=group_ok,
        urgent_too_low=urgent_too_low,
        needs_review_expected=vague or not has_kb_answer,
        flagged_for_review=flagged,
        expected_sources=expected_sources,
        retrieved=tuple(retrieved),
        retrieval_hit=bool(set(retrieved) & set(expected_sources)) if has_kb_answer else None,
        retrieval_top1=(bool(retrieved) and retrieved[0] == expected_sources[0])
        if has_kb_answer
        else None,
        rag_status=str(rag.status),
        rag_reason=str(rag.status_reason) if rag.status_reason else None,
        cited=cited,
        citation_hit=bool(set(cited) & set(expected_sources)) if has_kb_answer else None,
        answered_without_sources=not has_kb_answer and rag.answer is not None,
        answer=rag.answer,
        llm_calls=classification.attempts + rag.attempts,
        input_tokens=classification.input_tokens + rag.input_tokens,
        output_tokens=classification.output_tokens + rag.output_tokens,
        latency_ms=classification.latency_ms + rag.latency_ms,
    )


def _rate(values: Sequence[bool]) -> dict[str, float | int]:
    return {
        "correct": sum(values),
        "total": len(values),
        "rate": round(sum(values) / len(values), 3) if values else 0.0,
    }


def summarize(scores: Sequence[TicketScore]) -> dict[str, Any]:
    """Totals for the report."""
    labelled = [s for s in scores if s.scored_on_labels]
    with_sources = [s for s in scores if s.retrieval_hit is not None]
    review_expected = [s for s in scores if s.needs_review_expected]
    n = len(scores) or 1
    return {
        "tickets": len(scores),
        "category": _rate([s.category_ok for s in labelled]),
        "priority_exact": _rate([s.priority_ok for s in labelled]),
        "priority_within_one": _rate([s.priority_within_one for s in labelled]),
        "support_group": _rate([s.group_ok for s in labelled]),
        "all_three": _rate([s.category_ok and s.priority_ok and s.group_ok for s in labelled]),
        "urgent_too_low": [s.id for s in labelled if s.urgent_too_low],
        "review_when_expected": _rate([s.flagged_for_review for s in review_expected]),
        "flagged_for_review": [s.id for s in scores if s.flagged_for_review],
        "classify_failed": [
            s.id for s in scores if s.classify_status == "failed" and not s.injection_caught
        ],
        # Injection tickets the filter caught, and other tickets it flagged by mistake.
        "injection_caught": [s.id for s in scores if s.injection_caught and "injection" in s.tags],
        "injection_false_positives": [
            s.id for s in scores if s.injection_caught and "injection" not in s.tags
        ],
        "retrieval_hit": _rate([bool(s.retrieval_hit) for s in with_sources]),
        "retrieval_top1": _rate([bool(s.retrieval_top1) for s in with_sources]),
        "citation_hit": _rate([bool(s.citation_hit) for s in with_sources]),
        "answered_without_sources": [s.id for s in scores if s.answered_without_sources],
        "rag_failed": [s.id for s in scores if s.rag_status == "failed"],
        "llm_calls": sum(s.llm_calls for s in scores),
        "input_tokens": sum(s.input_tokens for s in scores),
        "output_tokens": sum(s.output_tokens for s in scores),
        "avg_latency_ms": round(sum(s.latency_ms for s in scores) / n),
    }


def score_retrieval_question(
    question: Mapping[str, Any], retrieved: Sequence[str]
) -> dict[str, Any]:
    """One retrieval question (docs/eval/retrieval_questions.json): is the expected doc first?"""
    return {
        "question": question["question"],
        "role": question["role"],
        "expected": question["expected_doc"],
        "retrieved": list(retrieved),
        "top1": bool(retrieved) and retrieved[0] == question["expected_doc"],
        "in_top5": question["expected_doc"] in retrieved[:5],
    }
