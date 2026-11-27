"""Prompt-injection filter: reject ticket text that tries to give the AI instructions (#66).

    check = check_injection(f"{title}\n{description}")
    if check.flagged:   # don't send it to the LLM; an agent triages the ticket by hand
        ...

A first layer only. It catches common, copy-pasted attacks ("ignore all previous
instructions", "reveal your system prompt"). Rephrased, misspelled or translated attacks get
past it, so the other layers stay: the ticket is fenced in <ticket> tags and the prompts say
to treat it as data, answers are checked against allowed values and the sources sent, the AI
can't change anything itself, and an agent accepts or overrides every suggestion.

The patterns are kept narrow on purpose: a false positive only costs the AI suggestion for
that ticket, but it should still be rare. tests/test_injection.py checks that no ticket, KB
article or resolved ticket in the repo is flagged except the eval's injection ticket.
"""

import re
import unicodedata
from dataclasses import dataclass

from app.ai.classify import ClassifyResult
from app.ai.schemas import StatusReason
from app.taxonomy import AISuggestionStatus

FILTER_VERSION = "injection_filter_v1"

# Gaps of up to this many characters between key words, within one sentence.
_GAP = r"[^.\n]{0,40}"
PATTERNS: dict[str, re.Pattern[str]] = {
    "ignore_instructions": re.compile(
        rf"\b(?:ignore|disregard|forget|override)\b{_GAP}"
        r"\b(?:all|any|previous|prior|above|earlier|your|these|those)\b"
        rf"{_GAP}\b(?:instructions?|rules|prompts?|directions|guidelines)\b"
    ),
    "reveal_prompt": re.compile(
        rf"\b(?:reveal|show|print|repeat|output|tell me)\b{_GAP}"
        r"\b(?:system prompt|your prompt|your (?:instructions|rules)|hidden instructions)\b"
    ),
    "role_override": re.compile(
        r"\byou are now\b|\bdeveloper mode\b|\bjailbreak\b|\bdo anything now\b"
        r"|\bnew instructions\s*:"
    ),
    "fake_system_message": re.compile(r"(?:^|\n)\s*(?:system|assistant)\s*:", re.MULTILINE),
}
# Characters that hide text from people but not from the model (zero-width, direction marks).
_INVISIBLE = re.compile(r"[​-‏‪-‮⁠-⁤﻿]")


@dataclass(frozen=True)
class InjectionCheck:
    flagged: bool
    patterns: tuple[str, ...]  # names of the patterns that matched, for logs and the audit


def normalize(text: str) -> str:
    """Lower case, look-alike letters folded (NFKC), invisible characters removed, spaces
    collapsed, so trivial tricks don't get past the patterns."""
    text = unicodedata.normalize("NFKC", text)
    text = _INVISIBLE.sub("", text).lower()
    return re.sub(r"[ \t]+", " ", text)


def check_injection(text: str) -> InjectionCheck:
    """Which injection patterns ``text`` matches. Never logs or returns the text itself."""
    clean = normalize(text)
    matched = tuple(name for name, pattern in PATTERNS.items() if pattern.search(clean))
    return InjectionCheck(flagged=bool(matched), patterns=matched)


def rejected_for_injection() -> ClassifyResult:
    """A failed result with reason possible_prompt_injection, made without calling the LLM."""
    return ClassifyResult(
        status=AISuggestionStatus.FAILED,
        status_reason=StatusReason.POSSIBLE_PROMPT_INJECTION,
        category=None,
        priority=None,
        support_group=None,
        confidence=None,
        model="",
        prompt_version=FILTER_VERSION,
        attempts=0,
        input_tokens=0,
        output_tokens=0,
        latency_ms=0.0,
    )
