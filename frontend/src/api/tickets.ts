import { apiRequest } from './client'
import type {
  ApprovalRequest,
  Comment,
  CommentCreate,
  SupportGroup,
  Ticket,
  TicketCreate,
  TicketStats,
  TicketUpdate,
  TriageHint,
} from './types'

/**
 * React Query cache keys. Everything ticket-related sits under ['tickets'], so invalidating
 * ticketKeys.all refreshes lists, queues, details and stats after a change.
 */
export const ticketKeys = {
  all: ['tickets'] as const,
  mine: ['tickets', 'list', 'mine'] as const,
  everyone: ['tickets', 'list', 'all'] as const,
  queue: (groupId: number) => ['tickets', 'queue', groupId] as const,
  detail: (id: number) => ['tickets', 'detail', id] as const,
  comments: (id: number) => ['tickets', 'detail', id, 'comments'] as const,
  ai: (id: number) => ['tickets', 'detail', id, 'ai'] as const,
  stats: ['tickets', 'stats'] as const,
  triageHints: ['tickets', 'triage-hints'] as const,
  groups: ['groups'] as const,
}

/** Tickets the signed-in user has raised, newest first. */
export function listMyTickets(): Promise<Ticket[]> {
  return apiRequest<Ticket[]>('/tickets?mine=true')
}

/** Every ticket, newest first (agents and admins; employees get only their own). */
export function listAllTickets(): Promise<Ticket[]> {
  return apiRequest<Ticket[]>('/tickets')
}

/** Untriaged open tickets: triage due time and the AI's suggestion, most urgent first (#188). */
export function listTriageHints(): Promise<TriageHint[]> {
  return apiRequest<TriageHint[]>('/tickets/triage-hints')
}

/** Open tickets routed to a support group, oldest first. */
export function listQueue(groupId: number): Promise<Ticket[]> {
  return apiRequest<Ticket[]>(`/tickets/queues/${groupId}`)
}

export function getTicket(id: number): Promise<Ticket> {
  return apiRequest<Ticket>(`/tickets/${id}`)
}

export function createTicket(ticket: TicketCreate): Promise<Ticket> {
  return apiRequest<Ticket>('/tickets', { method: 'POST', body: ticket })
}

/** Status changes follow the lifecycle rules; the server answers 409 for a disallowed one. */
export function updateTicket(id: number, changes: TicketUpdate): Promise<Ticket> {
  return apiRequest<Ticket>(`/tickets/${id}`, { method: 'PATCH', body: changes })
}

/** Oldest first. */
export function listComments(ticketId: number): Promise<Comment[]> {
  return apiRequest<Comment[]>(`/tickets/${ticketId}/comments`)
}

export function addComment(ticketId: number, comment: CommentCreate): Promise<Comment> {
  return apiRequest<Comment>(`/tickets/${ticketId}/comments`, { method: 'POST', body: comment })
}

/** A manager approves or rejects a service request (admins only). */
export function decideApproval(ticketId: number, request: ApprovalRequest): Promise<Ticket> {
  return apiRequest<Ticket>(`/tickets/${ticketId}/approval`, { method: 'POST', body: request })
}

export function listGroups(): Promise<SupportGroup[]> {
  return apiRequest<SupportGroup[]>('/tickets/groups')
}

export function getStats(): Promise<TicketStats> {
  return apiRequest<TicketStats>('/tickets/stats')
}
