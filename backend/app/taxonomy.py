"""Shared allowed values used by the AI, the knowledge base and the ticket API.

These must match the frontend (frontend/src/api/types.ts); a test checks this.
Change them only as a team: the frontend, seed data, AI prompts and KB docs all depend on them.
"""

from enum import StrEnum


class TicketCategory(StrEnum):
    ACCESS = "access"
    SOFTWARE = "software"
    HARDWARE = "hardware"
    NETWORK = "network"
    EMAIL = "email"
    CLOUD = "cloud"
    SECURITY = "security"
    OTHER = "other"


class TicketPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AISuggestionStatus(StrEnum):
    PENDING = "pending"  # AI is still working on it
    READY = "ready"  # suggestion available
    NEEDS_REVIEW = "needs_review"  # available, but a human must check it (see ReviewReason)
    FAILED = "failed"  # LLM error, invalid AI output, or pending for too long
