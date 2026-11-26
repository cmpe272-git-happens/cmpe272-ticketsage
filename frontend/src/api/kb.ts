/** Self-service answers from docs/ai-api.md (POST /kb/suggest). */

import { apiRequest } from './client'
import type { SelfServiceAnswer } from './types'

/** The API accepts 10 to 2000 characters of text (422 otherwise). */
export const SUGGEST_MIN_CHARS = 10
export const SUGGEST_MAX_CHARS = 2000

export const kbKeys = {
  suggest: (text: string) => ['kb', 'suggest', text] as const,
}

/** Ask the knowledge base for a fix. Only public documents are searched, and nothing is stored. */
export function suggestAnswer(text: string): Promise<SelfServiceAnswer> {
  return apiRequest<SelfServiceAnswer>('/kb/suggest', { method: 'POST', body: { text } })
}
