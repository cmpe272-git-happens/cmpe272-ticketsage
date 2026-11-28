/** Readable labels and one-line summaries for audit log entries (backend/app/api/audit.py). */

import type { AIStatusReason, AuditEntry, TicketCategory, TicketPriority, TicketStatus } from '../api/types'
import { AI_REASON_LABELS, CATEGORY_LABELS, formatDateTime, PRIORITY_LABELS, STATUS_LABELS } from './labels'

const ACTION_LABELS: Record<string, string> = {
  'ticket.created': 'Created the ticket',
  'ticket.updated': 'Updated the ticket',
  'ticket.assigned': 'Assigned the ticket',
  'ticket.status_changed': 'Changed the status',
  'ticket.comment_added': 'Added a comment',
  'ticket.sla_breached': 'SLA breached',
  'ai_suggestion.created': 'AI suggested a triage',
  'ai_suggestion.feedback': 'Rated the AI suggestion',
  'ai_suggestion.accepted': 'Accepted the AI suggestion',
  'ai_suggestion.overridden': 'Overrode the AI suggestion',
  'workflow.started': 'Approval workflow started',
  'workflow.approved': 'Approved the request',
  'workflow.rejected': 'Rejected the request',
  'self_service.solved': 'Solved it with self-service (no ticket)',
}

const FIELD_LABELS: Record<string, string> = { assignee_id: 'assignee', group_id: 'support group' }

export function actionLabel(action: string): string {
  return ACTION_LABELS[action] ?? action
}

type Lookup = (id: number) => string | null

interface Names {
  groupName: Lookup
  personName: Lookup
}

const text = (value: unknown): string | null => (typeof value === 'string' && value ? value : null)
const id = (value: unknown): number | null => (typeof value === 'number' ? value : null)

function statusLabel(value: unknown): string {
  return STATUS_LABELS[value as TicketStatus] ?? String(value)
}

/** "Network & VPN · High · Network Ops" from {category, priority, group_id | support_group_id}. */
function triage(values: unknown, { groupName }: Names): string {
  if (!values || typeof values !== 'object') return ''
  const v = values as Record<string, unknown>
  const category = text(v.category)
  const priority = text(v.priority)
  const group = id(v.group_id) ?? id(v.support_group_id)
  return [
    category && (CATEGORY_LABELS[category as TicketCategory] ?? category),
    priority && (PRIORITY_LABELS[priority as TicketPriority] ?? priority),
    group !== null && groupName(group),
  ]
    .filter(Boolean)
    .join(' · ')
}

function aiCreated(d: Record<string, unknown>, names: Names): string {
  const reason = text(d.status_reason)
  if (d.status === 'failed') {
    return `No suggestion: ${reason ? AI_REASON_LABELS[reason as AIStatusReason] : 'the AI failed.'}`
  }
  const sources = Array.isArray(d.sources) ? d.sources.filter((s) => typeof s === 'string') : []
  const parts = [
    triage(d, names),
    typeof d.confidence === 'number' ? `${Math.round(d.confidence * 100)}% confident` : null,
    sources.length > 0 ? `cites ${sources.join(', ')}` : null,
    d.status === 'needs_review' ? 'needs review' : null,
    [text(d.model), text(d.prompt_version)].filter(Boolean).join(' / ') || null,
  ]
  return parts.filter(Boolean).join(' · ')
}

/** Everything simple in the details, for actions this file doesn't know. */
function generic(d: Record<string, unknown>): string {
  return Object.entries(d)
    .filter(([, value]) => value !== null && ['string', 'number', 'boolean'].includes(typeof value))
    .map(([key, value]) => `${key.replaceAll('_', ' ')}: ${String(value)}`)
    .join(', ')
}

/** A short, readable summary of what an entry recorded. */
export function describeEntry(entry: AuditEntry, names: Names): string {
  const d = entry.details
  switch (entry.action) {
    case 'ticket.created':
      return ''
    case 'ticket.status_changed':
      return `${statusLabel(d.from)} → ${statusLabel(d.to)}`
    case 'ticket.assigned': {
      const assignee = id(d.assignee_id)
      const group = id(d.group_id)
      const parts = [assignee === null ? 'Unassigned' : `To ${names.personName(assignee)}`]
      if (group !== null) parts.push(names.groupName(group) ?? '')
      return parts.filter(Boolean).join(' · ')
    }
    case 'ticket.updated': {
      const fields = Array.isArray(d.fields) ? d.fields.map((f) => FIELD_LABELS[String(f)] ?? String(f)) : []
      return fields.length > 0 ? `Changed ${fields.join(', ')}` : ''
    }
    case 'ticket.comment_added':
      return id(d.comment_id) === null ? '' : `Comment #${d.comment_id}`
    case 'ticket.sla_breached':
      return text(d.due_at) ? `Was due ${formatDateTime(d.due_at as string)}` : ''
    case 'ai_suggestion.created':
      return aiCreated(d, names)
    case 'ai_suggestion.feedback': {
      const rated = (r: unknown) => (r === 'up' ? 'helpful' : r === 'down' ? 'not helpful' : null)
      const now = rated(d.rating)
      const before = rated(d.previous)
      const comment = text(d.comment)
      return [
        now ? `Marked ${now}` : '',
        before && before !== now ? ` (was ${before})` : '',
        comment ? `: "${comment}"` : '',
      ].join('')
    }
    case 'ai_suggestion.accepted':
      return `Applied ${triage(d.applied, names)}`
    case 'ai_suggestion.overridden': {
      const note = text(d.note)
      return `AI said ${triage(d.ai, names)}; applied ${triage(d.applied, names)}${note ? `. Note: "${note}"` : ''}`
    }
    case 'workflow.started':
      return d.status === 'fallback_pending'
        ? 'Waiting for a manager (tracked in TicketSage; workflow engine unavailable)'
        : 'Waiting for a manager (Camunda process started)'
    case 'workflow.approved':
    case 'workflow.rejected':
      return text(d.note) ? `Note: "${d.note}"` : ''
    default:
      return generic(d)
  }
}
