/** Display text for API enum values, plus date formatting. */

import type {
  AIStatusReason,
  Role,
  TicketCategory,
  TicketPriority,
  TicketStatus,
  TicketType,
} from '../api/types'

export const ROLE_LABELS: Record<Role, string> = {
  employee: 'Employee',
  agent: 'Support agent',
  admin: 'Admin',
}

export const TYPE_LABELS: Record<TicketType, string> = {
  incident: 'Incident',
  request: 'Service request',
}

export const STATUS_LABELS: Record<TicketStatus, string> = {
  new: 'New',
  assigned: 'Assigned',
  in_progress: 'In progress',
  resolved: 'Resolved',
  closed: 'Closed',
  escalated: 'Escalated',
}

export const PRIORITY_LABELS: Record<TicketPriority, string> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
  critical: 'Critical',
}

export const CATEGORY_LABELS: Record<TicketCategory, string> = {
  access: 'Account & access',
  software: 'Software & apps',
  hardware: 'Laptop & devices',
  network: 'Network & VPN',
  email: 'Email & calendar',
  cloud: 'Cloud resources',
  security: 'Security & lost devices',
  other: 'Other',
}

export const AI_REASON_LABELS: Record<AIStatusReason, string> = {
  low_confidence: 'The AI is not confident about this classification.',
  no_relevant_sources: 'No matching knowledge-base article was found, so there is no suggested fix.',
  llm_error: 'The AI service returned an error.',
  invalid_ai_output: 'The AI returned an answer that could not be used.',
  timed_out: 'The AI took too long to answer.',
}

/** "You" for the viewer, otherwise the name from the API (#187), or "#id" if it is missing. */
export function assigneeLabel(assigneeId: number | null, viewerId: number, name?: string | null): string {
  if (assigneeId === null) return 'Unassigned'
  if (assigneeId === viewerId) return 'You'
  return name || `Agent #${assigneeId}`
}

export function requesterLabel(ticket: { requester_id: number; requester_name?: string | null }, viewerId: number) {
  if (ticket.requester_id === viewerId) return 'You'
  return ticket.requester_name || `Employee #${ticket.requester_id}`
}

const dateFormat = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeStyle: 'short' })

export function formatDateTime(iso: string): string {
  return dateFormat.format(new Date(iso))
}

const relativeFormat = new Intl.RelativeTimeFormat('en-US', { numeric: 'auto' })

/** "just now", "5 minutes ago", "3 hours ago", "2 days ago". */
export function timeAgo(iso: string, now: number = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000)
  if (seconds > -60) return 'just now'
  const minutes = Math.round(seconds / 60)
  if (minutes > -60) return relativeFormat.format(minutes, 'minute')
  const hours = Math.round(minutes / 60)
  if (hours > -24) return relativeFormat.format(hours, 'hour')
  return relativeFormat.format(Math.round(hours / 24), 'day')
}
