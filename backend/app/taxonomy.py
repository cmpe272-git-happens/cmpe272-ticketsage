"""Shared allowed values used by the AI, the knowledge base and the ticket API.

These must match the frontend (frontend/src/api/types.ts); a test checks this.
Change them only as a team: the frontend, seed data, AI prompts and KB docs all depend on them.
"""

from enum import StrEnum


class Role(StrEnum):
    """User roles. Employees see only public KB content; agents and admins see everything."""

    EMPLOYEE = "employee"
    AGENT = "agent"
    ADMIN = "admin"


class TicketType(StrEnum):
    INCIDENT = "incident"  # something is broken
    REQUEST = "request"  # the user needs something new (access, hardware, ...)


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


class TicketStatus(StrEnum):
    NEW = "new"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"
    ESCALATED = "escalated"


class AISuggestionStatus(StrEnum):
    PENDING = "pending"  # AI is still working on it
    READY = "ready"  # suggestion available
    NEEDS_REVIEW = "needs_review"  # available, but a human must check it (see ReviewReason)
    FAILED = "failed"  # LLM error, invalid AI output, or pending for too long


# Names of the support groups. The groups themselves are rows in the support_groups table
# (seed data); KB documents and resolved tickets refer to them by name, so the names must
# match the seed.
SUPPORT_GROUPS = ("Network Ops", "Service Desk", "Cloud", "Identity & Access")
