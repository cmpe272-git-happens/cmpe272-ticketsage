/**
 * Request and response shapes for the TicketSage REST API.
 *
 * Field names are snake_case, as FastAPI returns them. Keep this file in sync with
 * docs/api.md (tickets, comments, groups, stats) and docs/ai-api.md (AI suggestions).
 * backend/tests/test_ai_schemas.py reads the TicketType, TicketPriority and TicketCategory
 * unions below, so keep each one as a single `export type` followed by a blank line.
 */

export type Role = 'employee' | 'agent' | 'admin'

export interface User {
  id: number
  name: string
  email: string
  role: Role
  group_id: number | null
}

export interface LoginRequest {
  email: string
  password: string
}

export interface LoginResponse {
  access_token: string
  token_type: 'bearer'
  user: User
}

export type TicketType = 'incident' | 'request'

export type TicketStatus = 'new' | 'assigned' | 'in_progress' | 'resolved' | 'closed' | 'escalated'

export type TicketPriority = 'low' | 'medium' | 'high' | 'critical'

export type TicketCategory =
  | 'access'
  | 'software'
  | 'hardware'
  | 'network'
  | 'email'
  | 'cloud'
  | 'security'
  | 'other'

export interface Ticket {
  id: number
  number: string
  type: TicketType
  title: string
  description: string
  /** null until the requester picks one or AI triage fills it in. */
  category: TicketCategory | null
  /** null until the requester picks one or AI triage fills it in. */
  priority: TicketPriority | null
  status: TicketStatus
  requester_id: number
  assignee_id: number | null
  /** People's names (#187); the UI falls back to "#id" if one is missing. */
  requester_name?: string | null
  /** null when unassigned. */
  assignee_name?: string | null
  group_id: number | null
  sla_due_at: string | null
  created_at: string
  resolved_at: string | null
  closed_at: string | null
  /** Manager approval of a service request; "not_required" for incidents. */
  workflow_status: WorkflowStatus
  /** The Camunda process instance; null when Camunda was unavailable (in-app fallback). */
  workflow_instance_id: string | null
}

/**
 * Service-request approval (backend/app/api/tickets.py, app/workers/camunda.py). Requests start
 * in "awaiting_approval" (Camunda) or "fallback_pending" (Camunda unavailable, tracked in-app);
 * the Camunda worker marks overdue ones "escalated" and finished ones "fulfilled" or "closed".
 */
export type WorkflowStatus =
  | 'not_required'
  | 'awaiting_approval'
  | 'fallback_pending'
  | 'escalated'
  | 'approved'
  | 'rejected'
  | 'fulfilled'
  | 'closed'

/** POST /tickets/{id}/approval (admins). The note is required and kept in the audit log. */
export interface ApprovalRequest {
  decision: 'approve' | 'reject'
  note: string
}

export interface TicketCreate {
  type: TicketType
  title: string
  description: string
  category: TicketCategory | null
  priority: TicketPriority | null
}

/** Body of PATCH /tickets/{id}. Only agents and admins may change status, assignee or group. */
export interface TicketUpdate {
  title?: string
  description?: string
  category?: TicketCategory | null
  priority?: TicketPriority | null
  status?: TicketStatus
  assignee_id?: number | null
  group_id?: number | null
}

export interface SupportGroup {
  id: number
  name: string
}

export interface Comment {
  id: number
  ticket_id: number
  author_id: number
  author_name?: string | null
  body: string
  /** Internal notes are for support staff only. */
  is_internal: boolean
  created_at: string
}

export interface CommentCreate {
  body: string
  is_internal: boolean
}

/** In-app notification written by the notification worker (docs/events.md). */
export interface Notification {
  id: number
  user_id: number
  ticket_id: number | null
  message: string
  read: boolean
  created_at: string
}

/**
 * GET /tickets/triage-hints (agents and admins, #188): for each open ticket nobody has
 * triaged yet, its triage due time and what the AI suggests. Only a suggestion: the ticket's
 * own priority, category and group stay unset until an agent decides. Never shown to employees.
 */
export interface TriageHint {
  ticket_id: number
  triage_due_at: string | null
  triage_breached: boolean
  /** null while the AI is pending, or if it failed. */
  ai_category: TicketCategory | null
  ai_priority: TicketPriority | null
  ai_support_group_id: number | null
}

/** GET /tickets/stats (admin only). */
export interface TicketStats {
  by_status: Partial<Record<TicketStatus, number>>
  by_priority: Partial<Record<TicketPriority, number>>
  sla_breaches: number
  /** accepted / (accepted + overridden), 0 to 1; 0 when nothing has been decided. */
  ai_acceptance_rate: number
  /** AI suggestions accepted or overridden so far (the rate's denominator). */
  ai_decisions: number
  /** Self-service answers shown on the New ticket form (#186). */
  self_service_shown: number
  /** "That fixed it" clicks: problems solved without a ticket. */
  self_service_solved: number
  /** solved / shown, 0 to 1; 0 when nothing was shown. */
  deflection_rate: number
}

// Audit log (admin only): backend/app/api/audit.py

/** "system" is entries with no person: AI suggestions and SLA breaches. */
export type AuditActorType = 'human' | 'system'

export interface AuditEntry {
  id: number
  created_at: string
  /** e.g. "ticket.status_changed", "ai_suggestion.accepted" */
  action: string
  actor_id: number | null
  actor_name: string | null
  actor_role: Role | null
  entity_type: string
  entity_id: number
  ticket_number: string | null
  details: Record<string, unknown>
}

/** GET /audit: one page of entries, newest first, and how many match in total. */
export interface AuditPage {
  items: AuditEntry[]
  total: number
}

export interface AuditFilters {
  ticket_number?: string
  actor_id?: number
  actor_type?: AuditActorType
  limit?: number
  offset?: number
}

// AI suggestions: docs/ai-api.md

export type AISuggestionStatus = 'pending' | 'ready' | 'needs_review' | 'failed'

export type AIStatusReason =
  | 'low_confidence'
  | 'no_relevant_sources'
  | 'llm_error'
  | 'invalid_ai_output'
  | 'timed_out'

export type AIDecision = 'accepted' | 'overridden'

export interface AISource {
  doc_id: string
  title: string
  section: string
  score: number
}

export interface AIClassification {
  category: TicketCategory
  priority: TicketPriority
  support_group: SupportGroup
  /** 0 to 1 */
  confidence: number
}

export interface AIResolution {
  answer: string
  sources: AISource[]
}

export interface AISuggestion {
  id: number
  ticket_id: number
  status: AISuggestionStatus
  status_reason: AIStatusReason | null
  classification: AIClassification | null
  resolution: AIResolution | null
  model: string | null
  prompt_version: string | null
  created_at: string
  decision: AIDecision | null
  decided_by: number | null
  decided_at: string | null
  /** Agents' thumbs up / down (#73); absent from older responses. */
  feedback?: AIFeedback | null
}

export interface OverrideRequest {
  suggestion_id: number
  category: TicketCategory
  priority: TicketPriority
  support_group_id: number
  note?: string
}

/** POST /kb/suggest: an answer from public KB documents while an employee types a ticket. */
export interface SelfServiceAnswer {
  /** null when nothing relevant was found or the AI failed; the form just lets them submit. */
  answer: string | null
  sources: AISource[]
  status_reason: AIStatusReason | null
}

// Feedback on AI suggestions (#73) and duplicate tickets (#70): docs/ai-api.md

export type FeedbackRating = 'up' | 'down'

/** Each agent has one vote per suggestion; voting again changes it. */
export interface AIFeedback {
  up: number
  down: number
  /** The caller's own vote. */
  mine: FeedbackRating | null
}

/** POST /tickets/{id}/ai-suggestion/feedback (agents, admins). */
export interface FeedbackRequest {
  suggestion_id: number
  rating: FeedbackRating
  /** Up to 500 characters; secrets are masked before it is saved. */
  comment?: string
}

/** A recent open ticket that looks like the same problem (cosine similarity 0.60 or more). */
export interface SimilarTicket {
  id: number
  number: string
  title: string
  status: TicketStatus
  created_at: string
  /** 0 to 1 */
  score: number
}
