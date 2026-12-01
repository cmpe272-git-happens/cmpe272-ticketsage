/**
 * In-memory data behind the mock API. Resets on page reload (and between tests).
 *
 * The rules copy the real backend: ticket endpoints from backend/app/api/tickets.py and
 * backend/app/services/tickets.py, AI suggestions from docs/ai-api.md.
 */

import type {
  AIClassification,
  AIResolution,
  AISuggestion,
  ApprovalRequest,
  AuditEntry,
  AuditFilters,
  AuditPage,
  Comment,
  FeedbackRating,
  FeedbackRequest,
  Notification,
  OverrideRequest,
  SimilarTicket,
  Ticket,
  TicketCategory,
  TicketCreate,
  TicketPriority,
  TicketStats,
  TicketUpdate,
  TriageHint,
  User,
  WorkflowStatus,
} from '../api/types'
import { canTransition, isOpen, isSupportStaff } from '../lib/lifecycle'
import { MOCK_GROUPS, MOCK_PASSWORD, MOCK_USERS } from './accounts'

const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE

/** Resolution targets agreed in docs/ai-api.md and KB-0020. */
const SLA_HOURS: Record<TicketPriority, number> = { critical: 4, high: 8, medium: 24, low: 72 }

/** Triage (response) targets from KB-0020 (#188); medium while the AI is pending. */
const RESPONSE_MINUTES: Record<TicketPriority, number> = { critical: 15, high: 60, medium: 240, low: 480 }

/** How long the mock "AI" takes to classify a new ticket. */
const AI_DELAY_MS = 4000

/** Thrown by db methods and turned into a FastAPI-style error response by the handlers. */
export class MockApiError extends Error {
  readonly status: number

  constructor(status: number, detail: string) {
    super(detail)
    this.status = status
  }
}

function ago(ms: number): string {
  return new Date(Date.now() - ms).toISOString()
}

function slaDue(createdAt: string, priority: TicketPriority | null): string | null {
  if (!priority) return null
  return new Date(new Date(createdAt).getTime() + SLA_HOURS[priority] * HOUR).toISOString()
}

function ticketNumber(type: Ticket['type'], id: number): string {
  return `${type === 'incident' ? 'INC' : 'REQ'}-${1000 + id}`
}

function group(id: number) {
  return MOCK_GROUPS.find((g) => g.id === id)!
}

type TicketSeed = Omit<Ticket, 'id' | 'number' | 'sla_due_at' | 'workflow_status' | 'workflow_instance_id'>

/** Approval state of the seeded service requests, by ticket id (the rest wait for approval). */
const SEED_WORKFLOW: Partial<Record<number, WorkflowStatus>> = { 2: 'approved', 5: 'awaiting_approval' }

/** Service requests start the Camunda approval process; incidents need no approval. */
function workflowFields(type: Ticket['type'], id: number, status?: WorkflowStatus) {
  return type === 'request'
    ? { workflow_status: status ?? ('awaiting_approval' as const), workflow_instance_id: `mock-process-${id}` }
    : { workflow_status: 'not_required' as const, workflow_instance_id: null }
}

function seedTickets(): Ticket[] {
  const seeds: TicketSeed[] = [
    {
      type: 'incident',
      title: 'VPN not connecting after password change',
      description:
        'Since I changed my password this morning, GlobalProtect says "authentication failed" every time I try to connect.',
      category: 'network',
      priority: 'high',
      status: 'in_progress',
      requester_id: 1,
      assignee_id: 4,
      group_id: 1,
      created_at: ago(3 * HOUR),
      resolved_at: null,
      closed_at: null,
    },
    {
      type: 'request',
      title: 'Need access to Salesforce',
      description: 'I joined the sales operations team and need a Salesforce license with the standard user profile.',
      category: 'access',
      priority: 'medium',
      status: 'assigned',
      requester_id: 1,
      assignee_id: 5,
      group_id: 4,
      created_at: ago(20 * HOUR),
      resolved_at: null,
      closed_at: null,
    },
    {
      type: 'incident',
      title: 'Outlook keeps asking for my password',
      description: 'Outlook on my laptop shows a password prompt every few minutes, even after I enter it.',
      category: 'email',
      priority: 'low',
      status: 'resolved',
      requester_id: 1,
      assignee_id: 4,
      group_id: 2,
      created_at: ago(75 * HOUR),
      resolved_at: ago(50 * HOUR),
      closed_at: null,
    },
    {
      type: 'incident',
      title: "Laptop won't boot after the Windows update",
      description: 'My laptop installed updates last night and now it shows a black screen with a spinning circle.',
      category: null,
      priority: null,
      status: 'new',
      requester_id: 2,
      assignee_id: null,
      group_id: null,
      created_at: ago(30 * MINUTE),
      resolved_at: null,
      closed_at: null,
    },
    {
      type: 'request',
      title: 'Adobe Acrobat Pro for contract redlines',
      description: 'Legal sends PDFs that I need to edit and sign. Can I get an Acrobat Pro license?',
      category: null,
      priority: null,
      status: 'new',
      requester_id: 2,
      assignee_id: null,
      group_id: null,
      created_at: ago(2 * HOUR),
      resolved_at: null,
      closed_at: null,
    },
    {
      type: 'incident',
      title: 'Emails to external customers are bouncing',
      description: 'Every email I send to a customer domain comes back with "550 rejected by policy".',
      category: 'email',
      priority: 'high',
      status: 'in_progress',
      requester_id: 2,
      assignee_id: 5,
      group_id: 2,
      created_at: ago(10 * HOUR),
      resolved_at: null,
      closed_at: null,
    },
    {
      type: 'incident',
      title: "Can't open the AWS console from the office network",
      description: 'The AWS sign-in page times out on office Wi-Fi but works on my phone hotspot.',
      category: 'cloud',
      priority: 'medium',
      status: 'escalated',
      requester_id: 2,
      assignee_id: null,
      group_id: 3,
      created_at: ago(6 * HOUR),
      resolved_at: null,
      closed_at: null,
    },
  ]

  return seeds.map((seed, index) => {
    const id = index + 1
    return {
      ...seed,
      id,
      number: ticketNumber(seed.type, id),
      sla_due_at: slaDue(seed.created_at, seed.priority),
      ...workflowFields(seed.type, id, SEED_WORKFLOW[id]),
    }
  })
}

function seedComments(): Comment[] {
  const seeds: Array<Omit<Comment, 'id'>> = [
    {
      ticket_id: 1,
      author_id: 1,
      body: 'It started right after I changed my password at 9am.',
      is_internal: false,
      created_at: ago(150 * MINUTE),
    },
    {
      ticket_id: 1,
      author_id: 4,
      body: 'Cached credentials in GlobalProtect, same as KB-0001. Checking the gateway logs with Network Ops.',
      is_internal: true,
      created_at: ago(2 * HOUR),
    },
    {
      ticket_id: 1,
      author_id: 4,
      body: 'Please sign out of GlobalProtect, sign back in with your new password and approve the MFA prompt.',
      is_internal: false,
      created_at: ago(1 * HOUR),
    },
    {
      ticket_id: 6,
      author_id: 5,
      body: "Friday's mail-flow rule change blocks external domains. Rolling it back.",
      is_internal: true,
      created_at: ago(4 * HOUR),
    },
  ]
  return seeds.map((seed, index) => ({ ...seed, id: index + 1 }))
}

const vpnFix: AIResolution = {
  answer:
    'Your VPN app still has your old password. Sign out of the VPN app, sign in with your new password, approve the MFA prompt and reconnect.',
  sources: [
    { doc_id: 'KB-0001', title: 'VPN not connecting', section: 'Fix', score: 0.72 },
    { doc_id: 'KB-0004', title: 'Password reset', section: 'Fix', score: 0.49 },
  ],
}

const laptopFix: AIResolution = {
  answer:
    'Hold the power button for 15 seconds to force a restart. If it stops at the spinning circle again, boot into recovery and uninstall the latest quality update.',
  sources: [
    { doc_id: 'KB-0043', title: "Laptop won't turn on or charge", section: 'Fix', score: 0.64 },
  ],
}

function seedSuggestions(): AISuggestion[] {
  const base = { model: 'claude-haiku', prompt_version: 'classify-v1', status_reason: null }
  const undecided = { decision: null, decided_by: null, decided_at: null }
  return [
    {
      ...base,
      id: 1,
      ticket_id: 1,
      status: 'ready',
      classification: { category: 'network', priority: 'high', support_group: group(1), confidence: 0.91 },
      resolution: vpnFix,
      created_at: ago(3 * HOUR - MINUTE),
      decision: 'accepted',
      decided_by: 4,
      decided_at: ago(2 * HOUR),
    },
    {
      ...base,
      id: 2,
      ticket_id: 3,
      status: 'ready',
      classification: { category: 'access', priority: 'medium', support_group: group(4), confidence: 0.67 },
      resolution: null,
      created_at: ago(75 * HOUR - MINUTE),
      decision: 'overridden',
      decided_by: 4,
      decided_at: ago(74 * HOUR),
    },
    {
      ...base,
      ...undecided,
      id: 3,
      ticket_id: 4,
      status: 'ready',
      classification: { category: 'hardware', priority: 'critical', support_group: group(2), confidence: 0.88 },
      resolution: laptopFix,
      created_at: ago(29 * MINUTE),
    },
    {
      ...base,
      ...undecided,
      id: 4,
      ticket_id: 5,
      status: 'needs_review',
      status_reason: 'no_relevant_sources',
      classification: { category: 'software', priority: 'low', support_group: group(2), confidence: 0.58 },
      resolution: null,
      created_at: ago(2 * HOUR - MINUTE),
    },
    {
      ...undecided,
      id: 5,
      ticket_id: 7,
      status: 'failed',
      status_reason: 'llm_error',
      classification: null,
      resolution: null,
      model: null,
      prompt_version: null,
      created_at: ago(6 * HOUR - MINUTE),
    },
  ]
}

function seedNotifications(): Notification[] {
  const seeds: Array<Omit<Notification, 'id'>> = [
    {
      user_id: 1,
      ticket_id: 3,
      message: 'Your ticket #3 was resolved.',
      read: true,
      created_at: ago(50 * HOUR),
    },
    {
      user_id: 1,
      ticket_id: 1,
      message: 'We received your ticket #1 "VPN not connecting after password change".',
      read: true,
      created_at: ago(3 * HOUR),
    },
    { user_id: 4, ticket_id: 1, message: 'Ticket #1 was assigned to you.', read: true, created_at: ago(3 * HOUR) },
    {
      user_id: 4,
      ticket_id: 1,
      message: 'New comment on ticket #1.',
      read: false,
      created_at: ago(150 * MINUTE),
    },
    {
      user_id: 1,
      ticket_id: 1,
      message: 'Your ticket #1 is now in progress.',
      read: false,
      created_at: ago(140 * MINUTE),
    },
    {
      user_id: 1,
      ticket_id: 1,
      message: 'New comment on your ticket #1.',
      read: false,
      created_at: ago(1 * HOUR),
    },
    {
      user_id: 2,
      ticket_id: 4,
      message: 'We received your ticket #4 "Laptop won\'t boot after the Windows update".',
      read: false,
      created_at: ago(30 * MINUTE),
    },
    {
      user_id: 5,
      ticket_id: 6,
      message: 'SLA breached: ticket #6 is overdue by 120 minutes.',
      read: false,
      created_at: ago(2 * HOUR),
    },
  ]
  return seeds.map((seed, index) => ({ ...seed, id: index + 1 }))
}

/** Stand-in for the LLM: keyword rules good enough to make the mock AI look plausible. */
function guessClassification(ticket: Ticket): AIClassification {
  const text = `${ticket.title} ${ticket.description}`.toLowerCase()
  const rules: Array<[RegExp, TicketCategory, number]> = [
    [/vpn|wi-?fi|network|internet/, 'network', 1],
    [/password|locked|access|permission|sso|mfa/, 'access', 4],
    [/laptop|printer|monitor|keyboard|boot|battery/, 'hardware', 2],
    [/outlook|email|calendar|teams/, 'email', 2],
    [/aws|azure|cloud|vm|bucket/, 'cloud', 3],
    [/phish|virus|malware|stolen|lost/, 'security', 4],
    [/install|license|software|app/, 'software', 2],
  ]
  const match = rules.find(([pattern]) => pattern.test(text))
  const category: TicketCategory = match ? match[1] : 'other'
  const groupId = match ? match[2] : 2
  const urgent = /down|outage|can't work|cannot work|everyone|urgent/.test(text)
  return {
    category,
    priority: ticket.priority ?? (urgent ? 'high' : 'medium'),
    support_group: group(groupId),
    confidence: category === 'other' ? 0.55 : 0.84,
  }
}

/** One audit_log row (backend/app/models/core.py). actor_id null means the system or the AI. */
interface AuditRow {
  id: number
  created_at: string
  action: string
  actor_id: number | null
  ticket_id: number
  details: Record<string, unknown>
}

/** Details of ai_suggestion.created, as the AI worker writes them (labels and ids only). */
function aiCreatedDetails(suggestion: AISuggestion): Record<string, unknown> {
  const c = suggestion.classification
  return {
    suggestion_id: suggestion.id,
    status: suggestion.status,
    status_reason: suggestion.status_reason,
    category: c?.category ?? null,
    priority: c?.priority ?? null,
    support_group_id: c?.support_group.id ?? null,
    confidence: c?.confidence ?? null,
    sources: suggestion.resolution?.sources.map((source) => source.doc_id) ?? [],
    model: suggestion.model,
    prompt_version: suggestion.prompt_version,
  }
}

function aiValues(suggestion: AISuggestion) {
  const c = suggestion.classification!
  return { category: c.category, priority: c.priority, group_id: c.support_group.id, confidence: c.confidence }
}

/** The audit entries the seed data would have left behind. */
function seedAudit(): AuditRow[] {
  const rows: Array<Omit<AuditRow, 'id'>> = []
  for (const ticket of tickets) {
    rows.push({
      created_at: ticket.created_at,
      action: 'ticket.created',
      actor_id: ticket.requester_id,
      ticket_id: ticket.id,
      details: { number: ticket.number },
    })
  }
  for (const suggestion of suggestions) {
    if (suggestion.status === 'pending') continue
    rows.push({
      created_at: suggestion.created_at,
      action: 'ai_suggestion.created',
      actor_id: null,
      ticket_id: suggestion.ticket_id,
      details: aiCreatedDetails(suggestion),
    })
    if (suggestion.decision && suggestion.decided_at) {
      const ticket = tickets.find((t) => t.id === suggestion.ticket_id)!
      rows.push({
        created_at: suggestion.decided_at,
        action: `ai_suggestion.${suggestion.decision}`,
        actor_id: suggestion.decided_by,
        ticket_id: suggestion.ticket_id,
        details: {
          suggestion_id: suggestion.id,
          ai: aiValues(suggestion),
          applied: { category: ticket.category, priority: ticket.priority, group_id: ticket.group_id },
          note: null,
        },
      })
    }
  }
  for (const comment of comments) {
    rows.push({
      created_at: comment.created_at,
      action: 'ticket.comment_added',
      actor_id: comment.author_id,
      ticket_id: comment.ticket_id,
      details: { comment_id: comment.id },
    })
  }
  return rows.map((row, index) => ({ id: index + 1, ...row }))
}

let tickets = seedTickets()
let comments = seedComments()
let suggestions = seedSuggestions()
let notifications = seedNotifications()
let auditRows = seedAudit()
/** Self-service answers shown and "That fixed it" clicks (#186). */
let selfService = { shown: 0, solved: 0 }
/** When each pending suggestion becomes ready (mock AI latency). */
let readyAt = new Map<number, number>()
/** Agents' thumbs up / down per suggestion id: user id → rating (one vote each). */
let votes = new Map<number, Map<number, FeedbackRating>>()

/** The suggestion as the API returns it: with its vote counts and the caller's own vote. */
function withFeedback(suggestion: AISuggestion, user: User): AISuggestion {
  const cast = [...(votes.get(suggestion.id)?.entries() ?? [])]
  return {
    ...suggestion,
    feedback: {
      up: cast.filter(([, rating]) => rating === 'up').length,
      down: cast.filter(([, rating]) => rating === 'down').length,
      mine: votes.get(suggestion.id)?.get(user.id) ?? null,
    },
  }
}

const STOPWORDS = new Set(
  'the and for not can cant won wont with from that this have has since after keeps when will your about into need please get our'.split(' '),
)

/** Words of three or more letters, for the mock's stand-in for vector similarity. */
function words(text: string): Set<string> {
  return new Set(
    text
      .toLowerCase()
      .replace(/[^a-z0-9\s]/g, ' ')
      .split(/\s+/)
      .filter((w) => w.length >= 3 && !STOPWORDS.has(w)),
  )
}

/**
 * Like backend/app/ai/duplicates.py: recent open tickets that look like the same problem, best
 * first, at most 5, employees only their own. The real API compares embeddings (cosine 0.60 or
 * more); the mock counts shared words: at least two, covering half of the shorter text.
 */
function similarTickets(text: string, viewer: User, excludeId?: number): SimilarTicket[] {
  const asked = words(text)
  return tickets
    .filter((t) => t.id !== excludeId && isOpen(t.status))
    .filter((t) => viewer.role !== 'employee' || t.requester_id === viewer.id)
    .map((t) => {
      const theirs = words(`${t.title} ${t.description}`)
      const shared = [...asked].filter((w) => theirs.has(w)).length
      const overlap = shared / Math.max(1, Math.min(asked.size, theirs.size))
      return { t, shared, overlap }
    })
    .filter(({ shared, overlap }) => shared >= 2 && overlap >= 0.5)
    .sort((a, b) => b.overlap - a.overlap)
    .slice(0, 5)
    .map(({ t, overlap }) => ({
      id: t.id,
      number: t.number,
      title: t.title,
      status: t.status,
      created_at: t.created_at,
      score: Math.round(Math.min(0.95, 0.6 + 0.35 * overlap) * 100) / 100,
    }))
}

function userName(id: number | null): string | null {
  return id === null ? null : (MOCK_USERS.find((user) => user.id === id)?.name ?? null)
}

/** The names the backend adds to tickets and comments (#187). */
export function withNames(ticket: Ticket): Ticket {
  return { ...ticket, requester_name: userName(ticket.requester_id), assignee_name: userName(ticket.assignee_id) }
}

export function withAuthor(comment: Comment): Comment {
  return { ...comment, author_name: userName(comment.author_id) }
}

function nextId(rows: Array<{ id: number }>): number {
  return Math.max(0, ...rows.map((row) => row.id)) + 1
}

/** Like audit() in backend/app/services/tickets.py. */
function audit(actorId: number | null, action: string, ticketId: number, details: Record<string, unknown>): void {
  auditRows.push({
    id: nextId(auditRows),
    created_at: new Date().toISOString(),
    action,
    actor_id: actorId,
    ticket_id: ticketId,
    details,
  })
}

function requireAdmin(user: User): void {
  if (user.role !== 'admin') throw new MockApiError(403, 'Insufficient role')
}

/**
 * What the notification worker (backend/app/workers/notifications.py) writes for one event:
 * each person gets at most one message, and the person who caused the event gets none.
 * Pass actorId null for the "we received your ticket" confirmation the requester does get.
 */
function notify(ticket: Ticket, actorId: number | null, planned: Array<[number | null, string]>): void {
  const notified = new Set<number>()
  for (const [userId, message] of planned) {
    if (userId === null || userId === actorId || notified.has(userId)) continue
    notified.add(userId)
    notifications.push({
      id: nextId(notifications),
      user_id: userId,
      ticket_id: ticket.id,
      message,
      read: false,
      created_at: new Date().toISOString(),
    })
  }
}

function viewableTicket(id: number, user: User): Ticket {
  const ticket = tickets.find((t) => t.id === id)
  if (!ticket || !(isSupportStaff(user.role) || ticket.requester_id === user.id)) {
    throw new MockApiError(404, 'Ticket not found')
  }
  return ticket
}

function requireStaff(user: User): void {
  if (!isSupportStaff(user.role)) throw new MockApiError(403, 'Insufficient role')
}

function latestSuggestion(ticketId: number): AISuggestion | null {
  const forTicket = suggestions.filter((s) => s.ticket_id === ticketId)
  const latest = forTicket.at(-1) ?? null
  if (latest?.status === 'pending' && Date.now() >= (readyAt.get(latest.id) ?? Infinity)) {
    const ticket = tickets.find((t) => t.id === ticketId)!
    const classification = guessClassification(ticket)
    Object.assign(latest, {
      status: classification.category === 'other' ? 'needs_review' : 'ready',
      status_reason: classification.category === 'other' ? 'low_confidence' : null,
      classification,
      resolution: null,
      model: 'claude-haiku',
      prompt_version: 'classify-v1',
    } satisfies Partial<AISuggestion>)
    audit(null, 'ai_suggestion.created', ticketId, aiCreatedDetails(latest))
  }
  return latest
}

function decide(ticketId: number, suggestionId: number, user: User): { ticket: Ticket; suggestion: AISuggestion } {
  requireStaff(user)
  const ticket = viewableTicket(ticketId, user)
  const suggestion = latestSuggestion(ticketId)
  if (!suggestion || suggestion.id !== suggestionId) {
    throw new MockApiError(409, "This is not the ticket's latest AI suggestion")
  }
  if (suggestion.decision) throw new MockApiError(409, 'This suggestion already has a decision')
  if (suggestion.status === 'pending' || suggestion.status === 'failed') {
    throw new MockApiError(409, `Cannot decide on a ${suggestion.status} suggestion`)
  }
  return { ticket, suggestion }
}

export const db = {
  /** Restore the seed data. Called after every test. */
  reset(): void {
    tickets = seedTickets()
    comments = seedComments()
    suggestions = seedSuggestions()
    notifications = seedNotifications()
    auditRows = seedAudit()
    selfService = { shown: 0, solved: 0 }
    readyAt = new Map()
    votes = new Map()
  },

  /** Count a self-service answer shown, or "That fixed it" (POST /kb/suggest/solved). */
  recordSelfService(kind: 'shown' | 'solved'): void {
    selfService[kind] += 1
  },

  authenticate(email: unknown, password: unknown): User | null {
    if (password !== MOCK_PASSWORD || typeof email !== 'string') return null
    return MOCK_USERS.find((user) => user.email === email.trim().toLowerCase()) ?? null
  },

  tokenFor(user: User): string {
    return `mock-token-${user.id}`
  },

  userForToken(token: string): User | null {
    const match = /^mock-token-(\d+)$/.exec(token)
    return match ? (MOCK_USERS.find((user) => user.id === Number(match[1])) ?? null) : null
  },

  /** Ordered by name, like the backend. */
  groups() {
    return [...MOCK_GROUPS].sort((a, b) => a.name.localeCompare(b.name))
  },

  ticketsFor(user: User, { mine }: { mine: boolean }): Ticket[] {
    const visible =
      mine || user.role === 'employee' ? tickets.filter((ticket) => ticket.requester_id === user.id) : tickets
    return [...visible].sort((a, b) => b.created_at.localeCompare(a.created_at))
  },

  queue(groupId: number, user: User): Ticket[] {
    requireStaff(user)
    return tickets
      .filter((ticket) => ticket.group_id === groupId && isOpen(ticket.status))
      .sort((a, b) => a.created_at.localeCompare(b.created_at))
  },

  getTicket(id: number, user: User): Ticket {
    return viewableTicket(id, user)
  },

  createTicket(input: TicketCreate, requester: User): Ticket {
    const id = nextId(tickets)
    const createdAt = new Date().toISOString()
    const ticket: Ticket = {
      id,
      number: ticketNumber(input.type, id),
      type: input.type,
      title: input.title,
      description: input.description,
      category: input.category,
      priority: input.priority,
      status: 'new',
      requester_id: requester.id,
      assignee_id: null,
      group_id: null,
      sla_due_at: slaDue(createdAt, input.priority),
      created_at: createdAt,
      resolved_at: null,
      closed_at: null,
      ...workflowFields(input.type, id),
    }
    tickets.push(ticket)
    audit(requester.id, 'ticket.created', id, { number: ticket.number })
    if (ticket.type === 'request') audit(null, 'workflow.started', id, { status: ticket.workflow_status })

    // TicketCreated starts AI triage: a pending suggestion that is ready a few seconds later.
    const suggestionId = nextId(suggestions)
    suggestions.push({
      id: suggestionId,
      ticket_id: id,
      status: 'pending',
      status_reason: null,
      classification: null,
      resolution: null,
      model: null,
      prompt_version: null,
      created_at: createdAt,
      decision: null,
      decided_by: null,
      decided_at: null,
    })
    readyAt.set(suggestionId, Date.now() + AI_DELAY_MS)

    notify(ticket, null, [[requester.id, `We received your ticket #${id} "${ticket.title}".`]])
    return ticket
  },

  /** Same checks, in the same order, as update_ticket in backend/app/api/tickets.py. */
  updateTicket(id: number, changes: TicketUpdate, user: User): Ticket {
    const ticket = viewableTicket(id, user)
    if (user.role === 'employee' && ticket.requester_id !== user.id) {
      throw new MockApiError(403, 'Insufficient role')
    }
    const { status, assignee_id, group_id, ...fields } = changes
    const before = { status: ticket.status, assignee_id: ticket.assignee_id, group_id: ticket.group_id }
    if (!isSupportStaff(user.role) && ('category' in changes || 'priority' in changes)) {
      throw new MockApiError(403, 'Only agents can triage tickets')
    }

    if (status !== undefined && status !== ticket.status) {
      if (!isSupportStaff(user.role)) throw new MockApiError(403, 'Only agents can change ticket status')
      if (!canTransition(ticket.status, status)) {
        throw new MockApiError(409, `Cannot transition from ${ticket.status} to ${status}`)
      }
      ticket.status = status
      if (status === 'resolved') ticket.resolved_at = new Date().toISOString()
      if (status === 'closed') ticket.closed_at = new Date().toISOString()
    }
    if (assignee_id !== undefined || group_id !== undefined) {
      if (!isSupportStaff(user.role)) throw new MockApiError(403, 'Only agents can assign tickets')
      if (assignee_id !== undefined) ticket.assignee_id = assignee_id
      if (group_id !== undefined) ticket.group_id = group_id
    }
    Object.assign(ticket, fields)

    if (ticket.status !== before.status) {
      audit(user.id, 'ticket.status_changed', id, { from: before.status, to: ticket.status })
    }
    if (assignee_id !== undefined || group_id !== undefined) {
      audit(user.id, 'ticket.assigned', id, { assignee_id: ticket.assignee_id, group_id: ticket.group_id })
    }
    audit(user.id, 'ticket.updated', id, { fields: Object.keys(changes) })

    // TicketAssigned, then TicketStatusChanged / TicketResolved / TicketClosed.
    if (ticket.assignee_id !== before.assignee_id || ticket.group_id !== before.group_id) {
      notify(ticket, user.id, [
        [ticket.assignee_id, `Ticket #${id} was assigned to you.`],
        [ticket.requester_id, `Your ticket #${id} was assigned to a support agent.`],
      ])
    }
    if (ticket.status !== before.status) {
      const outcome =
        ticket.status === 'resolved'
          ? `Your ticket #${id} was resolved.`
          : ticket.status === 'closed'
            ? `Your ticket #${id} was closed.`
            : `Your ticket #${id} is now ${ticket.status.replace('_', ' ')}.`
      notify(ticket, user.id, [[ticket.requester_id, outcome]])
    }
    return ticket
  },

  /** Oldest first. Like the backend today, this includes internal notes for every caller. */
  comments(ticketId: number, user: User): Comment[] {
    viewableTicket(ticketId, user)
    return comments
      .filter((comment) => comment.ticket_id === ticketId)
      .sort((a, b) => a.created_at.localeCompare(b.created_at))
  },

  addComment(ticketId: number, body: string, isInternal: boolean, user: User): Comment {
    const ticket = viewableTicket(ticketId, user)
    const comment: Comment = {
      id: nextId(comments),
      ticket_id: ticketId,
      author_id: user.id,
      body,
      is_internal: isInternal,
      created_at: new Date().toISOString(),
    }
    comments.push(comment)
    audit(user.id, 'ticket.comment_added', ticketId, { comment_id: comment.id })
    notify(ticket, user.id, [
      [ticket.assignee_id, `New comment on ticket #${ticketId}.`],
      // Internal notes never reach the requester.
      [isInternal ? null : ticket.requester_id, `New comment on your ticket #${ticketId}.`],
    ])
    return comment
  },

  /** The user's notifications, newest first. */
  notificationsFor(user: User): Notification[] {
    return notifications
      .filter((notification) => notification.user_id === user.id)
      .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id)
  },

  markNotificationRead(id: number, user: User): Notification {
    const notification = notifications.find((n) => n.id === id)
    if (!notification || notification.user_id !== user.id) {
      throw new MockApiError(404, 'Notification not found')
    }
    notification.read = true
    return notification
  },

  /** Same rules as triage_hints in backend/app/api/tickets.py. */
  triageHints(user: User): TriageHint[] {
    requireStaff(user)
    return tickets
      .filter(
        (t) => t.status === 'new' && t.assignee_id === null && !(t.category && t.priority && t.group_id !== null),
      )
      .map((t) => {
        const latest = latestSuggestion(t.id)
        const ai = latest && (latest.status === 'ready' || latest.status === 'needs_review') ? latest.classification : null
        const due = new Date(t.created_at).getTime() + RESPONSE_MINUTES[ai?.priority ?? 'medium'] * MINUTE
        return {
          ticket_id: t.id,
          triage_due_at: new Date(due).toISOString(),
          triage_breached: due < Date.now(),
          ai_category: ai?.category ?? null,
          ai_priority: ai?.priority ?? null,
          ai_support_group_id: ai?.support_group.id ?? null,
        }
      })
      .sort((a, b) => a.triage_due_at.localeCompare(b.triage_due_at))
  },

  stats(user: User): TicketStats {
    if (user.role !== 'admin') throw new MockApiError(403, 'Insufficient role')
    const count = <K extends string>(key: (t: Ticket) => K | null) =>
      tickets.reduce<Partial<Record<K, number>>>((totals, ticket) => {
        const value = key(ticket)
        if (value) totals[value] = (totals[value] ?? 0) + 1
        return totals
      }, {})
    const decided = suggestions.filter((s) => s.decision)
    return {
      by_status: count((t) => t.status),
      by_priority: count((t) => t.priority),
      sla_breaches: tickets.filter(
        (t) => isOpen(t.status) && t.sla_due_at && new Date(t.sla_due_at).getTime() < Date.now(),
      ).length,
      ai_acceptance_rate: decided.length
        ? decided.filter((s) => s.decision === 'accepted').length / decided.length
        : 0,
      ai_decisions: decided.length,
      self_service_shown: selfService.shown,
      self_service_solved: selfService.solved,
      deflection_rate: selfService.shown ? Math.min(1, selfService.solved / selfService.shown) : 0,
    }
  },

  aiSuggestion(ticketId: number, user: User): AISuggestion {
    requireStaff(user)
    viewableTicket(ticketId, user)
    const suggestion = latestSuggestion(ticketId)
    if (!suggestion) throw new MockApiError(404, 'No AI suggestion for this ticket')
    return withFeedback(suggestion, user)
  },

  acceptSuggestion(ticketId: number, suggestionId: number, user: User): AISuggestion {
    const { ticket, suggestion } = decide(ticketId, suggestionId, user)
    const { category, priority, support_group } = suggestion.classification!
    const previous = { category: ticket.category, priority: ticket.priority, group_id: ticket.group_id }
    Object.assign(ticket, { category, priority, group_id: support_group.id })
    audit(user.id, 'ai_suggestion.accepted', ticketId, {
      suggestion_id: suggestion.id,
      ai: aiValues(suggestion),
      applied: { category, priority, group_id: support_group.id },
      previous,
      note: null,
    })
    Object.assign(suggestion, {
      decision: 'accepted',
      decided_by: user.id,
      decided_at: new Date().toISOString(),
    } satisfies Partial<AISuggestion>)
    return withFeedback(suggestion, user)
  },

  overrideSuggestion(ticketId: number, request: OverrideRequest, user: User): AISuggestion {
    const { ticket, suggestion } = decide(ticketId, request.suggestion_id, user)
    if (!MOCK_GROUPS.some((g) => g.id === request.support_group_id)) {
      throw new MockApiError(422, 'Unknown support group')
    }
    const previous = { category: ticket.category, priority: ticket.priority, group_id: ticket.group_id }
    const applied = { category: request.category, priority: request.priority, group_id: request.support_group_id }
    Object.assign(ticket, applied)
    audit(user.id, 'ai_suggestion.overridden', ticketId, {
      suggestion_id: suggestion.id,
      ai: aiValues(suggestion),
      applied,
      previous,
      note: request.note ?? null,
    })
    Object.assign(suggestion, {
      decision: 'overridden',
      decided_by: user.id,
      decided_at: new Date().toISOString(),
    } satisfies Partial<AISuggestion>)
    return withFeedback(suggestion, user)
  },

  /** POST /tickets/{id}/approval, like approve_ticket in backend/app/api/tickets.py. */
  decideApproval(ticketId: number, request: ApprovalRequest, user: User): Ticket {
    requireAdmin(user)
    const ticket = tickets.find((t) => t.id === ticketId)
    if (!ticket || ticket.type !== 'request') throw new MockApiError(404, 'Service request not found')
    const approved = request.decision === 'approve'
    ticket.workflow_status = approved ? 'approved' : 'rejected'
    audit(user.id, approved ? 'workflow.approved' : 'workflow.rejected', ticketId, { note: request.note })
    return ticket
  },

  /** GET /audit: newest first, like backend/app/api/audit.py. */
  auditLog(filters: AuditFilters, user: User): AuditPage {
    requireAdmin(user)
    const number = filters.ticket_number?.trim().toUpperCase()
    const matching = auditRows
      .filter((row) => {
        if (number && tickets.find((t) => t.id === row.ticket_id)?.number.toUpperCase() !== number) return false
        if (filters.actor_id !== undefined && row.actor_id !== filters.actor_id) return false
        if (filters.actor_type === 'human' && row.actor_id === null) return false
        if (filters.actor_type === 'system' && row.actor_id !== null) return false
        return true
      })
      .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id)
    const offset = filters.offset ?? 0
    const items = matching.slice(offset, offset + (filters.limit ?? 50)).map((row): AuditEntry => {
      const actor = MOCK_USERS.find((u) => u.id === row.actor_id)
      return {
        id: row.id,
        created_at: row.created_at,
        action: row.action,
        actor_id: row.actor_id,
        actor_name: actor?.name ?? null,
        actor_role: actor?.role ?? null,
        entity_type: 'ticket',
        entity_id: row.ticket_id,
        ticket_number: tickets.find((t) => t.id === row.ticket_id)?.number ?? null,
        details: row.details,
      }
    })
    return { items, total: matching.length }
  },

  /** GET /audit/actors: people who appear in the audit log, by name. */
  auditActors(user: User): User[] {
    requireAdmin(user)
    const ids = new Set(auditRows.map((row) => row.actor_id))
    return MOCK_USERS.filter((u) => ids.has(u.id)).sort((a, b) => a.name.localeCompare(b.name))
  },

  /** POST /tickets/similar: likely duplicates while a ticket is being typed. */
  similarToDraft(title: string, description: string, user: User): SimilarTicket[] {
    return similarTickets(`${title} ${description}`, user)
  },

  /** GET /tickets/{id}/similar: likely duplicates of an existing ticket (404 if not visible). */
  similarToTicket(ticketId: number, user: User): SimilarTicket[] {
    const ticket = viewableTicket(ticketId, user)
    return similarTickets(`${ticket.title} ${ticket.description}`, user, ticketId)
  },

  /** POST /tickets/{id}/ai-suggestion/feedback: one vote per agent; voting again changes it. */
  rateSuggestion(ticketId: number, request: FeedbackRequest, user: User): AISuggestion {
    requireStaff(user)
    viewableTicket(ticketId, user)
    const suggestion = suggestions.find((s) => s.id === request.suggestion_id && s.ticket_id === ticketId)
    if (!suggestion) throw new MockApiError(409, "This suggestion isn't this ticket's")
    if (suggestion.status === 'pending' || suggestion.status === 'failed') {
      throw new MockApiError(409, `A ${suggestion.status} suggestion can't be rated`)
    }
    const cast = votes.get(suggestion.id) ?? new Map<number, FeedbackRating>()
    const previous = cast.get(user.id) ?? null
    cast.set(user.id, request.rating)
    votes.set(suggestion.id, cast)
    audit(user.id, 'ai_suggestion.feedback', ticketId, {
      suggestion_id: suggestion.id,
      rating: request.rating,
      previous,
      comment: request.comment ?? null,
      model: suggestion.model,
      prompt_version: suggestion.prompt_version,
    })
    return withFeedback(suggestion, user)
  },
}
