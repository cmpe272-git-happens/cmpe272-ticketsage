/** AI suggestion endpoints from docs/ai-api.md. */

import { ApiError, apiRequest } from './client'
import type { AISuggestion, OverrideRequest } from './types'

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
