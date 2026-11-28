"""Request and response models for the AI suggestion and self-service endpoints.

The human-readable contract, with examples, is docs/ai-api.md. A test checks that
every example there is valid against these models.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.taxonomy import AISuggestionStatus, TicketCategory, TicketPriority

# A suggestion still "pending" after this long is reported as failed (timed_out).
AI_PENDING_TIMEOUT_SECONDS = 120

Score = Annotated[float, Field(ge=0.0, le=1.0)]


class StatusReason(StrEnum):
    """Why a suggestion needs review or failed."""

    # needs_review
    LOW_CONFIDENCE = "low_confidence"
    NO_RELEVANT_SOURCES = "no_relevant_sources"
    # failed
    LLM_ERROR = "llm_error"
    INVALID_AI_OUTPUT = "invalid_ai_output"
    TIMED_OUT = "timed_out"
    # The text tried to give the AI instructions, so it wasn't sent to the LLM (#66).
    POSSIBLE_PROMPT_INJECTION = "possible_prompt_injection"


REVIEW_REASONS = frozenset({StatusReason.LOW_CONFIDENCE, StatusReason.NO_RELEVANT_SOURCES})
FAILURE_REASONS = frozenset(
    {
        StatusReason.LLM_ERROR,
        StatusReason.INVALID_AI_OUTPUT,
        StatusReason.TIMED_OUT,
        StatusReason.POSSIBLE_PROMPT_INJECTION,
    }
)


class AIDecision(StrEnum):
    ACCEPTED = "accepted"
    OVERRIDDEN = "overridden"


class FeedbackRating(StrEnum):
    UP = "up"
    DOWN = "down"


class _Strict(BaseModel):
    """Unknown fields are rejected, so typos and contract drift fail loudly."""

    model_config = ConfigDict(extra="forbid")


class KBSource(_Strict):
    """A knowledge-base document the AI used. One entry per document."""

    doc_id: str = Field(examples=["KB-0001"])
    title: str
    section: str = Field(description="Best-matching section heading, e.g. 'Fix'")
    score: Score = Field(description="Cosine similarity of the best-matching chunk (0 to 1)")


class SupportGroupRef(_Strict):
    id: int
    name: str


class Classification(_Strict):
    category: TicketCategory
    priority: TicketPriority
    support_group: SupportGroupRef
    confidence: Score


class Resolution(_Strict):
    answer: str
    sources: list[KBSource] = Field(description="Best match first, one entry per document")

    @model_validator(mode="after")
    def _one_entry_per_document(self) -> Self:
        doc_ids = [source.doc_id for source in self.sources]
        if len(doc_ids) != len(set(doc_ids)):
            raise ValueError("sources must list each document only once")
        return self


class FeedbackSummary(_Strict):
    """Agents' thumbs up / down on one suggestion."""

    up: int = Field(ge=0)
    down: int = Field(ge=0)
    mine: FeedbackRating | None = Field(default=None, description="The caller's own vote")


class AISuggestion(_Strict):
    """The AI's latest suggestion for a ticket, plus the agent's decision on it."""

    id: int
    ticket_id: int
    status: AISuggestionStatus
    status_reason: StatusReason | None = None
    classification: Classification | None = None
    resolution: Resolution | None = None
    model: str | None = None
    prompt_version: str | None = None
    created_at: datetime
    decision: AIDecision | None = None
    decided_by: int | None = Field(default=None, description="User id of the agent")
    decided_at: datetime | None = None
    feedback: FeedbackSummary | None = Field(
        default=None, description="Thumbs up / down; null while pending or failed"
    )

    @model_validator(mode="after")
    def _consistent_with_status(self) -> Self:
        has_result = self.status in (AISuggestionStatus.READY, AISuggestionStatus.NEEDS_REVIEW)
        if has_result and self.classification is None:
            raise ValueError(f"classification is required when status is {self.status}")
        if not has_result and (
            self.classification or self.resolution or self.decision or self.feedback
        ):
            raise ValueError(f"a {self.status} suggestion has no results or decision")

        expected_reasons = {
            AISuggestionStatus.NEEDS_REVIEW: REVIEW_REASONS,
            AISuggestionStatus.FAILED: FAILURE_REASONS,
        }.get(self.status)
        if expected_reasons is None and self.status_reason is not None:
            raise ValueError(f"status_reason must be empty when status is {self.status}")
        if expected_reasons is not None and self.status_reason not in expected_reasons:
            raise ValueError(
                f"status {self.status} needs a status_reason from {sorted(expected_reasons)}"
            )

        decision_fields = (self.decision, self.decided_by, self.decided_at)
        if any(field is not None for field in decision_fields) and None in decision_fields:
            raise ValueError("decision, decided_by and decided_at must be set together")
        return self


class AcceptRequest(_Strict):
    suggestion_id: int


class OverrideRequest(_Strict):
    suggestion_id: int
    category: TicketCategory
    priority: TicketPriority
    support_group_id: int
    note: str | None = Field(default=None, max_length=500)


class FeedbackRequest(_Strict):
    suggestion_id: int
    rating: FeedbackRating
    comment: str | None = Field(default=None, max_length=500)


class SelfServiceRequest(_Strict):
    text: str = Field(min_length=10, max_length=2000)


class SelfServiceSolvedRequest(_Strict):
    """ "That fixed it": the KB articles the answer showed (#186)."""

    doc_ids: list[Annotated[str, Field(pattern=r"^[A-Z]{2,5}-\d{1,6}$")]] = Field(
        default_factory=list, max_length=10
    )


class SelfServiceAnswer(_Strict):
    """Answer for employees, built only from public KB documents."""

    answer: str | None
    sources: list[KBSource]
    status_reason: StatusReason | None = None

    @model_validator(mode="after")
    def _reason_when_no_answer(self) -> Self:
        if self.answer is None and self.status_reason is None:
            raise ValueError("status_reason is required when there is no answer")
        if self.answer is not None and self.status_reason is not None:
            raise ValueError("status_reason must be empty when there is an answer")
        return self
