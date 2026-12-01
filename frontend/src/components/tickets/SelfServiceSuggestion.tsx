import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { kbKeys, SUGGEST_MAX_CHARS, SUGGEST_MIN_CHARS, SUGGEST_TIMEOUT_MS, suggestAnswer } from '../../api/kb'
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
  /** The employee says the suggestion solved it, so no ticket is needed; gets the KB ids shown. */
  onSolved: (docIds: string[]) => void
  /** Give up on a suggestion after this long (tests use a short one). */
  timeoutMs?: number
}

/**
 * Self-service answer on the submit form (#56): while the employee describes the problem, look
 * for a fix in the public knowledge base. When nothing matches it says so in one quiet line;
 * when the request fails it shows nothing, so it never gets in the way of submitting the ticket. It never disables Submit, and
 * stops waiting after a minute (#184).
 */
export function SelfServiceSuggestion({ text, onSolved, timeoutMs = SUGGEST_TIMEOUT_MS }: SelfServiceSuggestionProps) {
  const current = text.trim().slice(0, SUGGEST_MAX_CHARS)
  const query = useDebouncedValue(current, SUGGEST_DEBOUNCE_MS)
  const enabled = query.length >= SUGGEST_MIN_CHARS
  const { data, isFetching, isPlaceholderData } = useQuery({
    queryKey: kbKeys.suggest(query),
    // Cancelled when the text changes, and given up after timeoutMs, so the spinner never hangs.
    queryFn: ({ signal }) => suggestAnswer(query, signal, timeoutMs),
    enabled,
    // Same text, same answer: don't spend another LLM call on it.
    staleTime: Infinity,
    // Keep the last answer on screen while the next one loads, instead of flickering.
    placeholderData: keepPreviousData,
    retry: false,
  })
  const answer = enabled ? data?.answer : null
  // #183: say so when a finished search found nothing, but only for the text on screen (not
  // while typing or loading). Errors, rate limits, timeouts and blocked text stay silent.
  const noMatch =
    enabled &&
    !isFetching &&
    !isPlaceholderData &&
    query === current &&
    data?.answer === null &&
    data.status_reason === 'no_relevant_sources'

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
            <Button variant="secondary" onClick={() => onSolved(data?.sources.map((source) => source.doc_id) ?? [])}>
              That fixed it
            </Button>
            <span className="text-xs text-slate-500">Still stuck? Submit the ticket and the team will pick it up.</span>
          </div>
        </section>
      ) : noMatch ? (
        <p className="text-sm text-slate-500">
          No quick fix found in the knowledge base. Submit the ticket and the team will pick it up.
        </p>
      ) : (
        enabled && isFetching && <Spinner label="Looking for a quick fix in the knowledge base" />
      )}
    </div>
  )
}
