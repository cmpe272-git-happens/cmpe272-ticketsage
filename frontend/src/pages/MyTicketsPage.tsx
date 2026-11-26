import { useQuery } from '@tanstack/react-query'
import { Link, useLocation, useNavigate } from 'react-router'

import { listMyTickets, ticketKeys } from '../api/tickets'
import type { Ticket } from '../api/types'
import { Alert } from '../components/ui/Alert'
import { PriorityBadge, StatusBadge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { Spinner } from '../components/ui/Spinner'
import { CATEGORY_LABELS, formatDateTime, TYPE_LABELS } from '../lib/labels'

function TicketTable({ tickets }: { tickets: Ticket[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
          <tr>
            <th scope="col" className="px-4 py-3">Ticket</th>
            <th scope="col" className="px-4 py-3">Title</th>
            <th scope="col" className="px-4 py-3">Category</th>
            <th scope="col" className="px-4 py-3">Priority</th>
            <th scope="col" className="px-4 py-3">Status</th>
            <th scope="col" className="px-4 py-3">Opened</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {tickets.map((ticket) => (
            <tr key={ticket.id} className="hover:bg-slate-50">
              <td className="whitespace-nowrap px-4 py-3">
                <span className="font-mono text-xs font-medium text-slate-900">{ticket.number}</span>
                <span className="block text-xs text-slate-500">{TYPE_LABELS[ticket.type]}</span>
              </td>
              <td className="max-w-md px-4 py-3">
                <Link
                  to={`/tickets/${ticket.id}`}
                  className="font-medium text-slate-900 hover:text-indigo-700 hover:underline"
                >
                  {ticket.title}
                </Link>
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                {ticket.category ? CATEGORY_LABELS[ticket.category] : '—'}
              </td>
              <td className="whitespace-nowrap px-4 py-3">
                <PriorityBadge priority={ticket.priority} />
              </td>
              <td className="whitespace-nowrap px-4 py-3">
                <StatusBadge status={ticket.status} />
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                <time dateTime={ticket.created_at}>{formatDateTime(ticket.created_at)}</time>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function MyTicketsPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const state = location.state as { created?: string; selfServed?: boolean } | null
  const created = state?.created
  const selfServed = state?.selfServed === true
  const dismiss = (
    <button
      type="button"
      onClick={() => navigate('.', { replace: true, state: null })}
      className="text-xs font-medium underline"
    >
      Dismiss
    </button>
  )
  const { data: tickets, isPending, isError, error, refetch } = useQuery({
    queryKey: ticketKeys.mine,
    queryFn: listMyTickets,
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">My tickets</h1>
          <p className="mt-1 text-sm text-slate-500">Incidents and requests you have raised.</p>
        </div>
        <Link to="/tickets/new" className={buttonClasses('primary')}>
          New ticket
        </Link>
      </div>

      {created && (
        <Alert tone="success" action={dismiss}>
          Ticket <strong>{created}</strong> was submitted. We will notify you as it moves along.
        </Alert>
      )}

      {selfServed && (
        <Alert tone="success" action={dismiss}>
          Glad that fixed it. No ticket was needed.
        </Alert>
      )}

      {isPending && <Spinner label="Loading your tickets" />}

      {isError && (
        <Alert
          tone="error"
          action={
            <Button variant="secondary" onClick={() => refetch()}>
              Try again
            </Button>
          }
        >
          Could not load your tickets. {error.message}
        </Alert>
      )}

      {tickets && tickets.length === 0 && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
          <h2 className="text-base font-semibold text-slate-900">No tickets yet</h2>
          <p className="mt-1 text-sm text-slate-500">
            When something breaks or you need access to a tool, raise a ticket and track it here.
          </p>
          <Link to="/tickets/new" className={buttonClasses('primary', 'mt-4')}>
            Raise your first ticket
          </Link>
        </div>
      )}

      {tickets && tickets.length > 0 && <TicketTable tickets={tickets} />}
    </div>
  )
}
