/** Self-service answers from docs/ai-api.md (POST /kb/suggest). */

import { apiRequest } from './client'
import type { SelfServiceAnswer } from './types'

/** The API accepts 10 to 2000 characters of text (422 otherwise). */
export const SUGGEST_MIN_CHARS = 10
export const SUGGEST_MAX_CHARS = 2000

export const kbKeys = {
  suggest: (text: string) => ['kb', 'suggest', text] as const,
}

/**
 * "That fixed it" (#186): count it for the deflection rate, with the KB articles shown. Only
 * the ids are sent, never the text the employee typed.
 */
export function recordSolved(docIds: string[]): Promise<null> {
  return apiRequest<null>('/kb/suggest/solved', { method: 'POST', body: { doc_ids: docIds } })
}

/**
 * Stop waiting for a suggestion after this long (#184). The backend gives up after 60 s too
 * (SELF_SERVICE_TIMEOUT_SECONDS), so the spinner never stays on screen.
 */
export const SUGGEST_TIMEOUT_MS = 60_000

/**
 * Ask the knowledge base for a fix. Only public documents are searched, and nothing is stored.
 * Fails (like a network error) after ``timeoutMs`` or when ``signal`` aborts.
 */
export async function suggestAnswer(
  text: string,
  signal?: AbortSignal,
  timeoutMs: number = SUGGEST_TIMEOUT_MS,
): Promise<SelfServiceAnswer> {
  const controller = new AbortController()
  const abort = () => controller.abort()
  const timer = setTimeout(abort, timeoutMs)
  signal?.addEventListener('abort', abort, { once: true })
  try {
    return await apiRequest<SelfServiceAnswer>('/kb/suggest', {
      method: 'POST',
      body: { text },
      signal: controller.signal,
    })
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', abort)
  }
}
