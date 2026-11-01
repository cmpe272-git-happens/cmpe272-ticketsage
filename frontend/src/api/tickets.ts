import { apiRequest } from './client'
import type { Ticket, TicketCreate } from './types'

/** React Query cache keys for tickets. */
export const ticketKeys = {
  all: ['tickets'] as const,
  mine: ['tickets', 'mine'] as const,
}

/** Tickets the signed-in user has raised, newest first. */
export function listMyTickets(): Promise<Ticket[]> {
  return apiRequest<Ticket[]>('/tickets?mine=true')
}

export function createTicket(ticket: TicketCreate): Promise<Ticket> {
  return apiRequest<Ticket>('/tickets', { method: 'POST', body: ticket })
}
