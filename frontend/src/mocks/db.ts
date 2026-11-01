/** In-memory data behind the mock API. Resets on page reload (and between tests). */

import type { Ticket, TicketCreate, TicketPriority, User } from '../api/types'
import { MOCK_PASSWORD, MOCK_USERS } from './accounts'

const HOUR = 60 * 60 * 1000

/** Placeholder resolution targets; the real ones come from the sla_policies table. */
const SLA_HOURS: Record<TicketPriority, number> = { critical: 4, high: 8, medium: 24, low: 72 }

function hoursAgo(hours: number): string {
  return new Date(Date.now() - hours * HOUR).toISOString()
}

function slaDue(createdAt: string, priority: TicketPriority | null): string | null {
  if (!priority) return null
  return new Date(new Date(createdAt).getTime() + SLA_HOURS[priority] * HOUR).toISOString()
}

function ticketNumber(type: Ticket['type'], id: number): string {
  return `${type === 'incident' ? 'INC' : 'REQ'}-${1000 + id}`
}

function seedTickets(): Ticket[] {
  const seeds: Array<Omit<Ticket, 'id' | 'number' | 'sla_due_at'>> = [
    {
      type: 'incident',
      title: 'VPN not connecting after password change',
      description:
        'Since I changed my password this morning, GlobalProtect says "authentication failed" every time I try to connect.',
      category: 'network',
      priority: 'high',
      status: 'in_progress',
      requester_id: 1,
      assignee_id: 2,
      group_id: 1,
      created_at: hoursAgo(3),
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
      assignee_id: null,
      group_id: 2,
      created_at: hoursAgo(26),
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
      assignee_id: 2,
      group_id: 1,
      created_at: hoursAgo(75),
      resolved_at: hoursAgo(50),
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
    }
  })
}

let tickets: Ticket[] = seedTickets()

export const db = {
  /** Restore the seed data. Called after every test. */
  reset(): void {
    tickets = seedTickets()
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

  ticketsFor(user: User, { mine }: { mine: boolean }): Ticket[] {
    const visible =
      mine || user.role === 'employee'
        ? tickets.filter((ticket) => ticket.requester_id === user.id)
        : tickets
    return [...visible].sort((a, b) => b.created_at.localeCompare(a.created_at))
  },

  findTicket(id: number): Ticket | null {
    return tickets.find((ticket) => ticket.id === id) ?? null
  },

  createTicket(input: TicketCreate, requester: User): Ticket {
    const id = Math.max(0, ...tickets.map((ticket) => ticket.id)) + 1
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
    }
    tickets.push(ticket)
    return ticket
  },
}
