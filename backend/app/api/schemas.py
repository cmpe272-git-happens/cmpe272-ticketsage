"""Pydantic request and response schemas for the core API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.taxonomy import TicketCategory, TicketPriority, TicketStatus, TicketType


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str
    group_id: int | None


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class TicketCreate(BaseModel):
    type: TicketType
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=10000)
    category: TicketCategory | None = None
    priority: TicketPriority | None = None


class TicketUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=3, max_length=10000)
    category: TicketCategory | None = None
    priority: TicketPriority | None = None
    status: TicketStatus | None = None
    assignee_id: int | None = None
    group_id: int | None = None


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    number: str
    type: TicketType
    title: str
    description: str
    category: TicketCategory | None
    priority: TicketPriority | None
    status: TicketStatus
    requester_id: int
    assignee_id: int | None
    # People's names, so the UI needn't show "#12" (#187). Never sent to the LLM.
    requester_name: str | None = None
    assignee_name: str | None = None
    group_id: int | None
    sla_due_at: datetime | None
    created_at: datetime
    resolved_at: datetime | None
    closed_at: datetime | None
    workflow_status: str
    workflow_instance_id: str | None


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)
    is_internal: bool = False


class CommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    ticket_id: int
    author_id: int
    author_name: str | None = None
    body: str
    is_internal: bool
    created_at: datetime


class GroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    ticket_id: int
    event_type: str
    message: str
    read: bool
    created_at: datetime


class StatsResponse(BaseModel):
    by_status: dict[str, int]
    by_priority: dict[str, int]
    sla_breaches: int
    # accepted / (accepted + overridden); 0.0 when no AI suggestion has been decided yet.
    ai_acceptance_rate: float
    # How many AI suggestions agents have accepted or overridden (the rate's denominator).
    ai_decisions: int = 0
    # Self-service on the New ticket form (#186): answers shown, "That fixed it" clicks, and
    # deflection_rate = solved / shown (0.0 when nothing was shown).
    self_service_shown: int = 0
    self_service_solved: int = 0
    deflection_rate: float = 0.0


class TriageHint(BaseModel):
    """For the agent queue (#188): an untriaged ticket's triage due time and what the AI
    suggests. Agents and admins only; employees never see AI suggestions."""

    ticket_id: int
    triage_due_at: datetime | None
    triage_breached: bool
    # The latest AI suggestion's values; None while the AI is pending or if it failed.
    ai_category: TicketCategory | None = None
    ai_priority: TicketPriority | None = None
    ai_support_group_id: int | None = None


class ApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    note: str = Field(min_length=1, max_length=2000)


class WorkflowStatusResponse(BaseModel):
    ticket_id: int
    status: str
    instance_id: str | None
    started_at: datetime | None
