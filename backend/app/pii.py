"""Mask secrets and personal data before text leaves the ticket.

Policy: docs/data-classification.md.

- ``mask_secrets(text)``: passwords, codes, keys, tokens, card numbers and SSNs. Use it
  when a ticket is saved, so nobody (agents and admins included) ever sees a secret.
- ``mask_pii(text, ...)``: everything ``mask_secrets`` masks, plus emails, phone numbers and
  the requester's own name and username. Use it before text goes to the LLM, the knowledge
  base or logs. It returns ``MaskedText``, the only type the LLM code accepts.

IP addresses, hostnames, asset tags and ticket or KB ids are Internal data and are kept.
Masking is pattern-based and can miss free-text personal data; see the policy's "Limits".
"""

import re
from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

PLACEHOLDERS = {
    "secret": "[SECRET]",
    "card": "[CARD]",
    "ssn": "[SSN]",
    "email": "[EMAIL]",
    "phone": "[PHONE]",
    "name": "[NAME]",
    "username": "[USERNAME]",
}
_PLACEHOLDER_VALUES = frozenset(PLACEHOLDERS.values())
_CREATED_BY_MASKER = object()


@dataclass(frozen=True)
class MaskResult:
    """Masked text and how many values of each kind were replaced."""

    text: str
    counts: Mapping[str, int]

    @property
    def total(self) -> int:
        return sum(self.counts.values())


@dataclass(frozen=True)
class MaskedText:
    """Text that has been through ``mask_pii``. Only this module can create it.

    The LLM code accepts ``MaskedText`` instead of ``str``, so raw ticket text can't be
    sent to the LLM by mistake.
    """

    text: str
    counts: Mapping[str, int]
    _token: object = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self._token is not _CREATED_BY_MASKER:
            raise TypeError("MaskedText can only be created by app.pii.mask_pii()")

    def __str__(self) -> str:
        return self.text


# --- Secrets ---------------------------------------------------------------------------

_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL
)
_TOKENS = [
    re.compile(r"\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]{10,}"),  # JWT
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),  # AWS access key id
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),  # API keys like sk-...
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),  # GitHub tokens
    re.compile(r"\bxox[abpr]-[A-Za-z0-9-]{10,}"),  # Slack tokens
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{20,}=*"),  # bearer tokens
]
_SECRET_WORDS = r"pass(?:word|wd|code|phrase)|pwd|pin|secret|api[ _-]?key|token"
# "password: x" / "pwd=x": a strong signal, so any value is masked.
_SECRET_STRONG = re.compile(rf"(?i)\b({_SECRET_WORDS})(\s*[:=]\s*)(\"[^\"]+\"|'[^']+'|\S+)")
# "my password is x": only masked if x looks like a password (digit, symbol or quotes),
# so "my password is expired" stays readable.
_SECRET_PHRASE = re.compile(
    rf"(?i)\b({_SECRET_WORDS})(\s+(?:is|was)\s+(?:still\s+)?)(\"[^\"]+\"|'[^']+'|\S+)"
)
_CODE = re.compile(
    r"(?i)\b((?:mfa|otp|verification|security|one[- ]time|sms|auth(?:entication)?)\s+code)"
    r"(\s*(?:is|was|:|=)?\s*)(\d{4,8})\b"
)


def _looks_like_password(value: str) -> bool:
    if value[0] in "\"'":
        return True
    return any(ch.isdigit() for ch in value) or any(not ch.isalnum() for ch in value[:-1])


# --- Sensitive PII ---------------------------------------------------------------------

_CARD_CANDIDATE = re.compile(r"(?<![\w-])\d(?:[ -]?\d){12,18}(?![\w-])")
_SSN = re.compile(r"(?<![\w-])(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}(?![\w-])")


def _passes_luhn(digits: str) -> bool:
    total = 0
    for position, char in enumerate(reversed(digits)):
        number = int(char)
        if position % 2 == 1:
            number = number * 2 - 9 if number > 4 else number * 2
        total += number
    return total % 10 == 0


# --- Contact PII -----------------------------------------------------------------------

_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(
    r"(?<![\w-])(?:\+?1[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?![\w-])"
    r"|(?<![\w-])\+\d{1,3}(?:[\s.-]?\d{2,4}){2,4}(?![\w-])"
)
_MIN_NAME_LENGTH = 3


# --- Masking ---------------------------------------------------------------------------


def _replace(pattern: re.Pattern[str], kind: str, text: str, counts: Counter[str]) -> str:
    def substitute(match: re.Match[str]) -> str:
        if match.group(0) in _PLACEHOLDER_VALUES:
            return match.group(0)
        counts[kind] += 1
        return PLACEHOLDERS[kind]

    return pattern.sub(substitute, text)


def _replace_value(
    pattern: re.Pattern[str],
    text: str,
    counts: Counter[str],
    keep: Callable[[str], bool] = lambda value: True,
) -> str:
    """Replace group 3 (the value) and keep the keyword and separator readable."""

    def substitute(match: re.Match[str]) -> str:
        keyword, separator, value = match.group(1), match.group(2), match.group(3)
        if value in _PLACEHOLDER_VALUES or not keep(value):
            return match.group(0)
        counts["secret"] += 1
        return f"{keyword}{separator}{PLACEHOLDERS['secret']}"

    return pattern.sub(substitute, text)


def _mask_secrets(text: str, counts: Counter[str]) -> str:
    text = _replace(_PRIVATE_KEY, "secret", text, counts)
    for pattern in _TOKENS:
        text = _replace(pattern, "secret", text, counts)
    text = _replace_value(_SECRET_STRONG, text, counts)
    text = _replace_value(_SECRET_PHRASE, text, counts, keep=_looks_like_password)
    text = _replace_value(_CODE, text, counts)

    def card(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        if 13 <= len(digits) <= 19 and _passes_luhn(digits):
            counts["card"] += 1
            return PLACEHOLDERS["card"]
        return match.group(0)

    text = _CARD_CANDIDATE.sub(card, text)
    return _replace(_SSN, "ssn", text, counts)


def _name_pattern(value: str) -> re.Pattern[str] | None:
    value = value.strip()
    if len(value) < _MIN_NAME_LENGTH:
        return None
    return re.compile(rf"(?i)(?<![\w.@-]){re.escape(value)}(?![\w@-])")


def mask_secrets(text: str) -> MaskResult:
    """Mask secrets and sensitive PII (cards, SSNs). Contact details are kept."""
    counts: Counter[str] = Counter()
    masked = _mask_secrets(text, counts)
    return MaskResult(text=masked, counts=MappingProxyType(dict(counts)))


def mask_pii(text: str, names: Iterable[str] = (), usernames: Iterable[str] = ()) -> MaskedText:
    """Mask secrets, sensitive PII and contact PII.

    ``names`` and ``usernames`` are the requester's known details (e.g. "Priya Nair",
    "priya.nair"); full names are also masked by their parts. Values shorter than 3
    characters are ignored to avoid masking ordinary words.
    """
    counts: Counter[str] = Counter()
    masked = _mask_secrets(text, counts)
    masked = _replace(_EMAIL, "email", masked, counts)
    masked = _replace(_PHONE, "phone", masked, counts)

    for username in usernames:
        if pattern := _name_pattern(username):
            masked = _replace(pattern, "username", masked, counts)
    name_parts: list[str] = []
    for name in names:
        name_parts.append(name)
        name_parts.extend(name.split())
    # Longest first, so "Priya Nair" is replaced as one name before "Priya" alone.
    for part in sorted(set(name_parts), key=len, reverse=True):
        if pattern := _name_pattern(part):
            masked = _replace(pattern, "name", masked, counts)

    return MaskedText(text=masked, counts=MappingProxyType(dict(counts)), _token=_CREATED_BY_MASKER)
