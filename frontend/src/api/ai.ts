/** AI suggestion endpoints from docs/ai-api.md. */

import { ApiError, apiRequest } from './client'
import type { AISuggestion, FeedbackRequest, OverrideRequest, SimilarTicket } from './types'

/** The latest suggestion for a ticket, or null if the AI hasn't been asked about it (404). */
export async function getAISuggestion(ticketId: number): Promise<AISuggestion | null> {
  try {
    return await apiRequest<AISuggestion>(`/tickets/${ticketId}/ai-suggestion`)
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}

export function acceptAISuggestion(ticketId: number, suggestionId: number): Promise<AISuggestion> {
  return apiRequest<AISuggestion>(`/tickets/${ticketId}/ai-suggestion/accept`, {
    method: 'POST',
    body: { suggestion_id: suggestionId },
  })
}

export function overrideAISuggestion(ticketId: number, request: OverrideRequest): Promise<AISuggestion> {
  return apiRequest<AISuggestion>(`/tickets/${ticketId}/ai-suggestion/override`, {
    method: 'POST',
    body: request,
  })
}

/** Thumbs up or down on a suggestion; returns it with the updated counts and the caller's vote. */
export function sendAIFeedback(ticketId: number, request: FeedbackRequest): Promise<AISuggestion> {
  return apiRequest<AISuggestion>(`/tickets/${ticketId}/ai-suggestion/feedback`, {
    method: 'POST',
    body: request,
  })
}

export const similarKeys = {
  draft: (title: string, description: string) => ['similar', 'draft', title, description] as const,
  ticket: (ticketId: number) => ['tickets', 'detail', ticketId, 'similar'] as const,
}

/** Likely duplicates of a ticket being typed (employees: only their own tickets). Best match first. */
export function findSimilarTickets(title: string, description: string): Promise<SimilarTicket[]> {
  return apiRequest<SimilarTicket[]>('/tickets/similar', { method: 'POST', body: { title, description } })
}

/** Likely duplicates of an existing ticket; [] until the AI worker has embedded it. */
export function listSimilarTickets(ticketId: number): Promise<SimilarTicket[]> {
  return apiRequest<SimilarTicket[]>(`/tickets/${ticketId}/similar`)
}
