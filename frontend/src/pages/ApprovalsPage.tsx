import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import { listAllTickets, ticketKeys } from '../api/tickets'
import type { Ticket } from '../api/types'
import { ApprovalForm } from '../components/tickets/ApprovalForm'
import { Alert } from '../components/ui/Alert'
import { WorkflowBadge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Spinner } from '../components/ui/Spinner'
import { CATEGORY_LABELS, formatDateTime, timeAgo } from '../lib/labels'
import { awaitsApproval, hasApproval } from '../lib/workflow'

const RECENT_LIMIT = 10

function WaitingRequest({ ticket }: { ticket: Ticket }) {
  const headingId = `approval-${ticket.id}`
  return (
    <article aria-labelledby={headingId} className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-mono text-sm font-medium text-slate-500">
            <Link to={`/tickets/${ticket.id}`} className="text-indigo-700 hover:underline">
              {ticket.number}
            </Link>
            {ticket.category && <span className="font-sans"> · {CATEGORY_LABELS[ticket.category]}</span>}
          </p>
          <h2 id={headingId} className="mt-1 text-base font-semibold text-slate-900">
            {ticket.title}
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Requested by {ticket.requester_name || `Employee #${ticket.requester_id}`} ·{' '}
            <time dateTime={ticket.created_at} title={formatDateTime(ticket.created_at)}>
              {timeAgo(ticket.created_at)}
            </time>
          </p>
        </div>
        <WorkflowBadge status={ticket.workflow_status} />
      </div>
      <p className="whitespace-pre-wrap text-sm text-slate-800">{ticket.description}</p>
      {ticket.workflow_status === 'fallback_pending' && (
        <p className="text-xs text-slate-500">
          The workflow engine was unavailable when this was raised, so TicketSage tracks this approval itself.
        </p>
      )}
      <ApprovalForm ticket={ticket} />
    </article>
  )
}

/** Approvals for IT managers (#59): service requests waiting for a decision, oldest first. */
export function ApprovalsPage() {
  const query = useQuery({ queryKey: ticketKeys.everyone, queryFn: listAllTickets })
  const requests = (query.data ?? []).filter(hasApproval)
  const waiting = requests.filter(awaitsApproval).sort((a, b) => a.created_at.localeCompare(b.created_at))
  const decided = requests.filter((t) => !awaitsApproval(t)).slice(0, RECENT_LIMIT)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Approvals</h1>
        <p className="mt-1 text-sm text-slate-500">
          Service requests waiting for an IT manager. Approve or reject each one with a note for the audit log.
        </p>
      </div>

      {query.isPending && <Spinner label="Loading service requests" />}

      {query.isError && (
        <Alert
          tone="error"
          action={
            <Button variant="secondary" onClick={() => void query.refetch()}>
              Try again
            </Button>
          }
        >
          Could not load the service requests. {query.error.message}
        </Alert>
      )}

      {query.isSuccess && (
        <section aria-labelledby="waiting-heading" className="space-y-4">
          <h2 id="waiting-heading" className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Waiting for approval ({waiting.length})
          </h2>
          {waiting.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white px-6 py-10 text-center shadow-sm">
              <p className="font-medium text-slate-900">No service requests are waiting for approval.</p>
              <p className="mt-1 text-sm text-slate-500">New requests appear here as soon as an employee submits one.</p>
            </div>
          ) : (
            waiting.map((ticket) => <WaitingRequest key={ticket.id} ticket={ticket} />)
          )}
        </section>
      )}

      {query.isSuccess && decided.length > 0 && (
        <section aria-labelledby="decided-heading" className="space-y-3">
          <h2 id="decided-heading" className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Decided
          </h2>
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white shadow-sm">
            {decided.map((ticket) => (
              <li key={ticket.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                <span className="text-sm text-slate-800">
                  <Link to={`/tickets/${ticket.id}`} className="font-mono font-medium text-indigo-700 hover:underline">
                    {ticket.number}
                  </Link>{' '}
                  {ticket.title}
                </span>
                <WorkflowBadge status={ticket.workflow_status} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
