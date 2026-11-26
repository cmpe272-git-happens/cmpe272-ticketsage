import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { kbKeys, SUGGEST_MAX_CHARS, SUGGEST_MIN_CHARS, suggestAnswer } from '../../api/kb'
import { useDebouncedValue } from '../../lib/useDebouncedValue'
import { Button } from '../ui/Button'
import { Spinner } from '../ui/Spinner'

/**
 * Wait this long after the last keystroke before asking. Each request can make an LLM call and
 * the API allows 10 a minute per user (docs/ai-api.md).
 */
export const SUGGEST_DEBOUNCE_MS = 800

interface SelfServiceSuggestionProps {
  /** What the employee has typed so far; empty until there is enough to search on. */
  text: string
  /** The employee says the suggestion solved it, so no ticket is needed. */
  onSolved: () => void
}

/**
 * Self-service answer on the submit form (#56): while the employee describes the problem, look
 * for a fix in the public knowledge base. When nothing matches, or the request fails, it shows
 * nothing, so it never gets in the way of submitting the ticket.
 */
export function SelfServiceSuggestion({ text, onSolved }: SelfServiceSuggestionProps) {
  const query = useDebouncedValue(text.trim().slice(0, SUGGEST_MAX_CHARS), SUGGEST_DEBOUNCE_MS)
  const enabled = query.length >= SUGGEST_MIN_CHARS
  const { data, isFetching } = useQuery({
    queryKey: kbKeys.suggest(query),
    queryFn: () => suggestAnswer(query),
    enabled,
    // Same text, same answer: don't spend another LLM call on it.
    staleTime: Infinity,
    // Keep the last answer on screen while the next one loads, instead of flickering.
    placeholderData: keepPreviousData,
    retry: false,
  })
  const answer = enabled ? data?.answer : null

  return (
    // A polite live region, so screen readers announce the suggestion when it appears.
    <div aria-live="polite">
      {answer ? (
        <section
          aria-labelledby="self-service-heading"
          className={`space-y-3 rounded-lg border border-indigo-200 bg-indigo-50/60 p-4 transition-opacity ${
            isFetching ? 'opacity-60' : ''
          }`}
        >
          <div>
            <h2 id="self-service-heading" className="text-sm font-semibold text-slate-900">
              Try this first
            </h2>
            <p className="text-xs text-slate-500">Suggested by TicketSage AI from the knowledge base.</p>
          </div>
          <p className="text-sm whitespace-pre-line text-slate-800">{answer}</p>
          {data && data.sources.length > 0 && (
            <ul aria-label="Knowledge base articles" className="space-y-1">
              {data.sources.map((source) => (
                <li key={`${source.doc_id}-${source.section}`} className="text-xs text-slate-600">
                  <span className="font-mono font-medium text-indigo-700">{source.doc_id}</span> {source.title} ›{' '}
                  {source.section} <span className="text-slate-400">({Math.round(source.score * 100)}% match)</span>
                </li>
              ))}
            </ul>
          )}
          <div className="flex flex-wrap items-center gap-3 border-t border-indigo-100 pt-3">
            <Button variant="secondary" onClick={onSolved}>
              That fixed it
            </Button>
            <span className="text-xs text-slate-500">Still stuck? Submit the ticket and the team will pick it up.</span>
          </div>
        </section>
      ) : (
        enabled && isFetching && <Spinner label="Looking for a quick fix in the knowledge base" />
      )}
    </div>
  )
}
