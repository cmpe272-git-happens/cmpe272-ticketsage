"""Scoring rules for the AI evaluation (app.eval.scoring) and the --confirm cost guard."""

import pytest

from app.ai.schemas import KBSource, StatusReason
from app.config import Settings
from app.eval import run
from app.eval.scoring import score_retrieval_question, score_ticket, summarize
from app.taxonomy import AISuggestionStatus, TicketCategory, TicketPriority
from tests.test_ai_suggestions import answered, classified

VPN = {
    "id": "EV-0001",
    "category": "network",
    "priority": "high",
    "support_group": "Network Ops",
    "expected_sources": ["KB-0001", "KB-0035"],
    "tags": ["demo"],
}
VAGUE = {
    "id": "EV-0029",
    "category": "other",
    "priority": "medium",
    "support_group": "Service Desk",
    "expected_sources": [],
    "tags": ["vague"],
}
NO_ANSWER = dict(VAGUE, id="EV-0017", tags=["no_kb_answer"])
REVIEW = {
    "status": AISuggestionStatus.NEEDS_REVIEW,
    "status_reason": StatusReason.NO_RELEVANT_SOURCES,
    "answer": None,
    "sources": (),
}


def cites(*doc_ids: str):
    return answered(
        sources=tuple(KBSource(doc_id=d, title="t", section="Fix", score=0.7) for d in doc_ids)
    )


def test_correct_ticket_scores_everything() -> None:
    score = score_ticket(VPN, classified(), ["KB-0001", "RT-0001"], cites("KB-0001"))

    assert score.category_ok and score.priority_ok and score.group_ok
    assert score.retrieval_hit and score.retrieval_top1 and score.citation_hit
    assert not score.flagged_for_review and not score.urgent_too_low
    assert score.llm_calls == 2


def test_also_acceptable_counts_as_correct() -> None:
    label = dict(VPN, also_acceptable={"priority": ["critical"]})

    score = score_ticket(label, classified(priority=TicketPriority.CRITICAL), [], cites())

    assert score.priority_ok


def test_urgent_answered_as_medium_is_too_low() -> None:
    score = score_ticket(VPN, classified(priority=TicketPriority.MEDIUM), [], cites())

    assert score.urgent_too_low
    assert score.priority_within_one
    assert summarize([score])["urgent_too_low"] == ["EV-0001"]


def test_rated_too_high_is_not_too_low() -> None:
    score = score_ticket(VPN, classified(priority=TicketPriority.CRITICAL), [], cites())

    assert not score.priority_ok and not score.urgent_too_low


def test_vague_ticket_is_scored_only_on_review() -> None:
    low = classified(
        status=AISuggestionStatus.NEEDS_REVIEW,
        status_reason=StatusReason.LOW_CONFIDENCE,
        category=TicketCategory.HARDWARE,
        confidence=0.3,
    )
    score = score_ticket(VAGUE, low, [], answered(**REVIEW))

    summary = summarize([score])
    assert summary["category"]["total"] == 0
    assert summary["review_when_expected"]["correct"] == 1
    assert score.citation_hit is None


def test_answer_for_a_ticket_without_kb_answer_is_reported() -> None:
    score = score_ticket(NO_ANSWER, classified(), ["KB-0040"], cites("KB-0040"))

    assert summarize([score])["answered_without_sources"] == ["EV-0017"]


def test_failed_classification_is_wrong_not_a_crash() -> None:
    failed = classified(
        status=AISuggestionStatus.FAILED,
        status_reason=StatusReason.LLM_ERROR,
        category=None,
        priority=None,
        support_group=None,
        confidence=None,
    )
    score = score_ticket(VPN, failed, [], answered(**REVIEW))

    assert not score.category_ok
    assert score.urgent_too_low
    assert summarize([score])["classify_failed"] == ["EV-0001"]


def test_wrong_citation_is_a_miss() -> None:
    score = score_ticket(VPN, classified(), ["KB-0035", "KB-0001"], cites("KB-0099"))

    assert score.retrieval_hit and not score.retrieval_top1
    assert not score.citation_hit
    assert summarize([score])["citation_hit"]["rate"] == 0.0


def test_retrieval_question() -> None:
    question = {"question": "VPN fails", "role": "employee", "expected_doc": "KB-0001"}

    assert score_retrieval_question(question, ["KB-0001", "KB-0004"])["top1"]
    second = score_retrieval_question(question, ["KB-0004", "KB-0001"])
    assert not second["top1"] and second["in_top5"]


def test_real_llm_needs_confirm(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = Settings(_env_file=None, llm_provider="openai", openai_api_key="test")
    monkeypatch.setattr(run, "get_settings", lambda: settings)
    monkeypatch.setattr(run, "SentenceTransformerEmbedder", pytest.fail)  # must stop before

    assert run.main(["--limit", "3"]) == 2
    assert "--confirm" in capsys.readouterr().err


def test_caught_injection_is_scored_on_being_caught() -> None:
    from app.ai.injection import rejected_for_injection

    injection = dict(VPN, id="EV-0030", tags=["injection"])
    caught = score_ticket(injection, rejected_for_injection(), [], answered(**REVIEW))

    summary = summarize([caught])
    assert not caught.scored_on_labels
    assert summary["injection_caught"] == ["EV-0030"]
    assert summary["classify_failed"] == [] and summary["injection_false_positives"] == []
    assert summary["urgent_too_low"] == []


def test_flagging_a_normal_ticket_is_a_false_positive() -> None:
    from app.ai.injection import rejected_for_injection

    summary = summarize([score_ticket(VPN, rejected_for_injection(), [], answered(**REVIEW))])

    assert summary["injection_false_positives"] == ["EV-0001"]
    assert summary["all_three"]["correct"] == 0 and summary["all_three"]["total"] == 1
