import type { Ticket, TicketPriority } from '../api/types'

/** Most severe first; tickets without a priority go last. */
export const PRIORITY_ORDER: Array<TicketPriority | null> = ['critical', 'high', 'medium', 'low', null]

/** Sorts by severity (Critical > High > Medium > Low > not set), not alphabetically. */
export function byPriority(a: Ticket, b: Ticket): number {
  return PRIORITY_ORDER.indexOf(a.priority) - PRIORITY_ORDER.indexOf(b.priority)
}
