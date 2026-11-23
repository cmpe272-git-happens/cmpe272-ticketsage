/** Ticket lifecycle rules, mirrored from ALLOWED_TRANSITIONS in backend/app/services/tickets.py. */

import type { Role, TicketStatus } from '../api/types'

export const ALLOWED_TRANSITIONS: Record<TicketStatus, TicketStatus[]> = {
  new: ['assigned', 'in_progress', 'escalated'],
  assigned: ['in_progress', 'escalated'],
  in_progress: ['resolved', 'escalated'],
  resolved: ['closed', 'in_progress'],
  closed: [],
  escalated: ['assigned', 'in_progress'],
}

export function canTransition(from: TicketStatus, to: TicketStatus): boolean {
  return ALLOWED_TRANSITIONS[from].includes(to)
}

/** Only support agents and admins move tickets through the lifecycle or assign them. */
export function isSupportStaff(role: Role): boolean {
  return role === 'agent' || role === 'admin'
}

export function isOpen(status: TicketStatus): boolean {
  return status !== 'resolved' && status !== 'closed'
}

/** Button text for moving a ticket from one status to another. */
export function transitionLabel(from: TicketStatus, to: TicketStatus): string {
  switch (to) {
    case 'in_progress':
      return from === 'resolved' ? 'Reopen' : 'Start work'
    case 'resolved':
      return 'Resolve'
    case 'closed':
      return 'Close'
    case 'escalated':
      return 'Escalate'
    case 'assigned':
      return 'Mark assigned'
    case 'new':
      return 'Mark new'
  }
}
