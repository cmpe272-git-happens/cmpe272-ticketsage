import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import { findSimilarTickets, listSimilarTickets, similarKeys } from '../../api/ai'
import type { SimilarTicket, Ticket } from '../../api/types'
import { STATUS_LABELS } from '../../lib/labels'
import { useDebouncedValue } from '../../lib/useDebouncedValue'

/** Wait this long after the last keystroke before looking for duplicates. */
export const DUPLICATE_DEBOUNCE_MS = 800

function SimilarList({ tickets, newTab = false }: { tickets: SimilarTicket[]; newTab?: boolean }) {
  return (
    <ul aria-label="Similar tickets" className="space-y-1">
      {tickets.map((ticket) => (
        <li key={ticket.id} className="text-sm text-slate-800">
          <Link
            to={`/tickets/${ticket.id}`}
            target={newTab ? '_blank' : undefined}
            rel={newTab ? 'noreferrer' : undefined}
            className="font-mono font-medium text-indigo-700 hover:underline"
          >
            {ticket.number}
            {newTab && <span className="sr-only"> (opens in a new tab)</span>}
          </Link>{' '}
          {ticket.title}
          <span className="text-slate-500">
            {' '}
            · {STATUS_LABELS[ticket.status]} · {Math.round(ticket.score * 100)}% match
          </span>
        </li>
      ))}
    </ul>
  )
}

/**
 * Duplicate warning on the submit form (#75; POST /tickets/similar). Employees see only their
 * own open tickets ("you may have reported this already"). Nothing shows when there are no
 * matches or the request fails, so it never blocks submitting.
 */
export function DuplicateWarning({ title, description, ownTickets }: { title: string; description: string; ownTickets: boolean }) {
  // Debounce one string, not an object, so the debounced value settles.
  const draft = useDebouncedValue(`${title.trim()}\n${description.trim()}`, DUPLICATE_DEBOUNCE_MS)
  const [draftTitle, draftDescription] = draft.split('\n', 2) as [string, string?]
  const enabled = draftTitle.length >= 3
  const { data } = useQuery({
    queryKey: similarKeys.draft(draftTitle, draftDescription ?? ''),
    queryFn: () => findSimilarTickets(draftTitle, draftDescription ?? ''),
    enabled,
    staleTime: Infinity,
    placeholderData: keepPreviousData,
    retry: false,
  })
  const matches = enabled ? (data ?? []) : []

  return (
    <div aria-live="polite">
      {matches.length > 0 && (
        <section aria-labelledby="duplicates-heading" className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-4">
          <h2 id="duplicates-heading" className="text-sm font-semibold text-amber-900">
            {ownTickets ? 'You may have reported this already' : 'This may already be reported'}
          </h2>
          <p className="text-xs text-amber-900">
            {ownTickets
              ? 'These open tickets of yours look like the same problem. Add to one of them, or submit a new ticket anyway.'
              : 'These open tickets look like the same problem.'}
          </p>
          <SimilarList tickets={matches} newTab />
        </section>
      )}
    </div>
  )
}

/**
 * Likely duplicates of a ticket, for agents on its page (GET /tickets/{id}/similar). Hidden when
 * there are none, when the AI worker hasn't embedded the ticket yet, or on an error.
 */
export function PossibleDuplicates({ ticket }: { ticket: Ticket }) {
  const { data } = useQuery({
    queryKey: similarKeys.ticket(ticket.id),
    queryFn: () => listSimilarTickets(ticket.id),
    retry: false,
  })
  if (!data || data.length === 0) return null

  return (
    <section aria-labelledby="possible-duplicates-heading" className="rounded-xl border border-amber-200 bg-amber-50/60 p-5 shadow-sm">
      <h2 id="possible-duplicates-heading" className="text-sm font-semibold text-slate-900">
        Possible duplicates
      </h2>
      <p className="mt-1 text-xs text-slate-600">
        Open tickets from the last 30 days that look like the same problem. Nothing is merged automatically.
      </p>
      <div className="mt-3">
        <SimilarList tickets={data} />
      </div>
    </section>
  )
}
