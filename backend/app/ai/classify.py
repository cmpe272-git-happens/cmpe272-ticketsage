"""Ticket classification: suggest a category, priority and support group, with a confidence.

    text = mask_pii(build_ticket_text(title, description, ticket_type), names=[...])
    result = classify(text, get_classify_llm())

The input must already be masked (``MaskedText``). The result says whether the suggestion is
ready, needs human review (low confidence) or failed, using the values of the AI contract
(docs/ai-api.md). It returns the support group's name; the caller maps it to the group id.
Nothing here writes to the database; the AI worker (#41) stores the result.
"""

import json
import logging
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.ai.llm.base import LLM, LLMError
from app.ai.schemas import StatusReason
from app.metrics import LLM_CALLS, observe_llm_response
from app.pii import MaskedText
from app.taxonomy import (
    SUPPORT_GROUPS,
    AISuggestionStatus,
    TicketCategory,
    TicketPriority,
    TicketType,
)

logger = logging.getLogger("app.ai.classify")

# v2 (2026-11-25): clearer category, priority and routing rules after the first eval
# (docs/eval/results/2026-11-25-openai-gpt-5.4-mini.md). v1 is kept for comparison.
PROMPT_VERSION = "classify_v2"
PROMPT_FILE = Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.md"
SCHEMA_NAME = "ticket_classification"
# Below this the suggestion is still shown, but marked for human review.
CONFIDENCE_THRESHOLD = 0.6
# Calls per ticket: the first answer plus one retry if it isn't valid.
MAX_ATTEMPTS = 2
_TICKET_TAG = re.compile(r"</?\s*ticket\s*>", re.IGNORECASE)

# What each category covers. A test checks every TicketCategory has an entry.
CATEGORY_HINTS: dict[TicketCategory, str] = {
    TicketCategory.ACCESS: "accounts, passwords, MFA, permissions, access to apps or folders",
    TicketCategory.SOFTWARE: "installing, licensing or errors in desktop or business apps",
    TicketCategory.HARDWARE: "laptops, monitors, printers, phones, peripherals, damage",
    TicketCategory.NETWORK: "VPN, Wi-Fi, internet, DNS, firewall, slow or no connection",
    TicketCategory.EMAIL: "mailboxes, calendars, distribution lists, sending or receiving mail",
    TicketCategory.CLOUD: "cloud accounts and resources (AWS, Azure, GCP), VMs, storage, costs",
    TicketCategory.SECURITY: "phishing, malware, suspicious activity, data leaks, lost devices",
    TicketCategory.OTHER: "anything that fits none of the above",
}


class ClassifierOutput(BaseModel):
    """What the model must return. Checked again here, whatever the provider promised."""

    model_config = ConfigDict(extra="forbid")

    category: TicketCategory
    priority: TicketPriority
    support_group: str
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("support_group")
    @classmethod
    def _known_group(cls, value: str) -> str:
        if value not in SUPPORT_GROUPS:
            raise ValueError(f"unknown support group {value!r}")
        return value


@dataclass(frozen=True)
class ClassifyResult:
    status: AISuggestionStatus
    status_reason: StatusReason | None
    category: TicketCategory | None
    priority: TicketPriority | None
    support_group: str | None  # name; the caller maps it to support_groups.id
    confidence: float | None
    model: str
    prompt_version: str
    attempts: int
    input_tokens: int
    output_tokens: int
    latency_ms: float


def output_schema() -> dict[str, Any]:
    """JSON schema sent to the provider (strict mode: every field required, no extras)."""
    return {
        "type": "object",
        "properties": {
            "category": {"type": "string", "enum": [c.value for c in TicketCategory]},
            "priority": {"type": "string", "enum": [p.value for p in TicketPriority]},
            "support_group": {"type": "string", "enum": list(SUPPORT_GROUPS)},
            "confidence": {"type": "number", "description": "0 to 1"},
        },
        "required": ["category", "priority", "support_group", "confidence"],
        "additionalProperties": False,
    }


@cache
def system_prompt() -> str:
    """The classification prompt, with the allowed values filled in from app.taxonomy."""
    categories = "\n".join(f"- {c.value}: {CATEGORY_HINTS[c]}" for c in TicketCategory)
    groups = "\n".join(f"- {g}" for g in SUPPORT_GROUPS)
    template = PROMPT_FILE.read_text(encoding="utf-8")
    return template.format(categories=categories, support_groups=groups).strip()


def build_ticket_text(title: str, description: str, ticket_type: TicketType | str) -> str:
    """The ticket as the model sees it. Mask the result with mask_pii() before classify().

    Ticket tags typed by the requester are removed, so the text can't close the
    <ticket> block early and pose as instructions.
    """
    title, description = (_TICKET_TAG.sub("", value).strip() for value in (title, description))
    return (
        f"<ticket>\nType: {TicketType(ticket_type).value}\nTitle: {title}\n"
        f"Description:\n{description}\n</ticket>"
    )


def classify(ticket: MaskedText, llm: LLM) -> ClassifyResult:
    """Classify one masked ticket. Never raises for LLM problems; they become a failed result."""
    schema = output_schema()
    input_tokens = output_tokens = 0
    latency_ms = 0.0
    model = llm.model

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = llm.generate_json(
                system=system_prompt(), user=ticket, schema=schema, schema_name=SCHEMA_NAME
            )
        except LLMError as exc:
            # The SDK already retried network errors and rate limits; don't retry again.
            logger.warning("Classification failed: %s", exc)
            LLM_CALLS.labels("classify", "error").inc()
            return _result(
                AISuggestionStatus.FAILED,
                StatusReason.LLM_ERROR,
                None,
                model,
                attempt,
                input_tokens,
                output_tokens,
                latency_ms,
            )
        model = response.model
        input_tokens += response.input_tokens
        output_tokens += response.output_tokens
        latency_ms += response.latency_ms
        observe_llm_response(
            "classify", response.latency_ms, response.input_tokens, response.output_tokens
        )

        try:
            output = ClassifierOutput.model_validate(json.loads(response.text))
        except (json.JSONDecodeError, ValidationError) as exc:
            LLM_CALLS.labels("classify", "invalid_output").inc()
            # Log only the error type; the answer may quote the ticket.
            logger.warning(
                "Invalid classifier output (attempt %d of %d): %s",
                attempt,
                MAX_ATTEMPTS,
                type(exc).__name__,
            )
            continue

        LLM_CALLS.labels("classify", "ok").inc()
        low = output.confidence < CONFIDENCE_THRESHOLD
        result = _result(
            AISuggestionStatus.NEEDS_REVIEW if low else AISuggestionStatus.READY,
            StatusReason.LOW_CONFIDENCE if low else None,
            output,
            model,
            attempt,
            input_tokens,
            output_tokens,
            latency_ms,
        )
        # Counts and labels only; never ticket text.
        logger.info(
            "Classified as %s/%s/%s (confidence %.2f, %s): model %s, %d+%d tokens, %.0f ms",
            output.category,
            output.priority,
            output.support_group,
            output.confidence,
            result.status,
            model,
            input_tokens,
            output_tokens,
            latency_ms,
        )
        return result

    return _result(
        AISuggestionStatus.FAILED,
        StatusReason.INVALID_AI_OUTPUT,
        None,
        model,
        MAX_ATTEMPTS,
        input_tokens,
        output_tokens,
        latency_ms,
    )


def _result(
    status: AISuggestionStatus,
    reason: StatusReason | None,
    output: ClassifierOutput | None,
    model: str,
    attempts: int,
    input_tokens: int,
    output_tokens: int,
    latency_ms: float,
) -> ClassifyResult:
    return ClassifyResult(
        status=status,
        status_reason=reason,
        category=output.category if output else None,
        priority=output.priority if output else None,
        support_group=output.support_group if output else None,
        confidence=output.confidence if output else None,
        model=model,
        prompt_version=PROMPT_VERSION,
        attempts=attempts,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=latency_ms,
    )


def fake_classification_reply(system: str, user: MaskedText) -> str:
    """Reply used by the fake LLM (LLM_PROVIDER=fake): a keyword guess, enough for demos
    and local runs without a key. Not a real classifier."""
    text = user.text.lower()
    rules = [
        (("vpn", "wi-fi", "wifi", "network", "dns"), "network", "Network Ops"),
        (("password", "access", "login", "mfa", "locked"), "access", "Identity & Access"),
        (("aws", "azure", "s3", "cloud"), "cloud", "Cloud"),
        (("email", "outlook", "mailbox"), "email", "Service Desk"),
        (("laptop", "printer", "monitor", "screen"), "hardware", "Service Desk"),
        (("phishing", "malware", "virus"), "security", "Service Desk"),
    ]
    for words, category, group in rules:
        if any(word in text for word in words):
            return json.dumps(
                {
                    "category": category,
                    "priority": "medium",
                    "support_group": group,
                    "confidence": 0.7,
                }
            )
    return json.dumps(
        {"category": "other", "priority": "low", "support_group": "Service Desk", "confidence": 0.3}
    )
