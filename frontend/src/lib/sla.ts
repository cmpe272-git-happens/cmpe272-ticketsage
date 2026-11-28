/** Where a ticket stands against its SLA resolution target. */

import type { Ticket } from '../api/types'
import { isOpen } from './lifecycle'

const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

/** An open ticket is "due soon" once less than this share of its SLA window is left. */
const WARNING_SHARE = 0.25

export type SlaState =
  | { kind: 'none' }
  | { kind: 'met' }
  | { kind: 'missed' }
  | { kind: 'on_track'; remainingMs: number }
  | { kind: 'due_soon'; remainingMs: number }
  | { kind: 'breached'; overdueMs: number }

type SlaFields = Pick<Ticket, 'status' | 'sla_due_at' | 'created_at' | 'resolved_at' | 'closed_at'>

export function slaState(ticket: SlaFields, now: number = Date.now()): SlaState {
  if (!ticket.sla_due_at) return { kind: 'none' }
  const due = new Date(ticket.sla_due_at).getTime()

  if (!isOpen(ticket.status)) {
    const finished = ticket.resolved_at ?? ticket.closed_at
    if (!finished) return { kind: 'none' }
    return new Date(finished).getTime() <= due ? { kind: 'met' } : { kind: 'missed' }
  }

  if (now > due) return { kind: 'breached', overdueMs: now - due }
  const window = due - new Date(ticket.created_at).getTime()
  const remainingMs = due - now
  return remainingMs < window * WARNING_SHARE
    ? { kind: 'due_soon', remainingMs }
    : { kind: 'on_track', remainingMs }
}

/** "2d 3h", "5h", "45m". */
export function formatDuration(ms: number): string {
  if (ms >= DAY) {
    const days = Math.floor(ms / DAY)
    const hours = Math.floor((ms % DAY) / HOUR)
    return hours ? `${days}d ${hours}h` : `${days}d`
  }
  if (ms >= HOUR) return `${Math.floor(ms / HOUR)}h`
  return `${Math.max(1, Math.floor(ms / MINUTE))}m`
}

/** Milliseconds until a triage due time (#188); negative once it has passed. */
export function triageRemainingMs(dueAt: string, now: number = Date.now()): number {
  return new Date(dueAt).getTime() - now
}

/** Sort key for queues: breached and soonest-due first, tickets without an SLA last. */
export function slaSortKey(ticket: Pick<Ticket, 'sla_due_at'>): number {
  return ticket.sla_due_at ? new Date(ticket.sla_due_at).getTime() : Number.POSITIVE_INFINITY
}
