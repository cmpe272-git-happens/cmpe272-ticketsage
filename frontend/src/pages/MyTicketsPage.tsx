import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useLocation, useNavigate } from 'react-router'

import { listMyTickets, ticketKeys } from '../api/tickets'
import type { Ticket, TicketPriority, TicketStatus, TicketType } from '../api/types'
import { Alert } from '../components/ui/Alert'
import { PriorityBadge, StatusBadge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { SelectField } from '../components/ui/fields'
import { SortableHeader } from '../components/ui/SortableHeader'
import { Spinner } from '../components/ui/Spinner'
import { CATEGORY_LABELS, formatDateTime, PRIORITY_LABELS, STATUS_LABELS, TYPE_LABELS } from '../lib/labels'
import { byPriority } from '../lib/priority'
import { nextSort, type SortState } from '../lib/sort'

type SortColumn = 'ticket' | 'category' | 'priority' | 'status' | 'opened'

const ALL_STATUSES: TicketStatus[] = ['new', 'assigned', 'in_progress', 'escalated', 'resolved', 'closed']

const categoryLabel = (ticket: Ticket) => (ticket.category ? CATEGORY_LABELS[ticket.category] : '')

function compareTickets(a: Ticket, b: Ticket, column: SortColumn): number {
  switch (column) {
    case 'ticket':
      return a.number.localeCompare(b.number)
    case 'category':
      return categoryLabel(a).localeCompare(categoryLabel(b))
    case 'priority':
      return byPriority(a, b)
    case 'status':
      return STATUS_LABELS[a.status].localeCompare(STATUS_LABELS[b.status])
    case 'opened':
      return a.created_at.localeCompare(b.created_at)
  }
}

function TicketTable({
  tickets,
  sort,
  onSort,
}: {
  tickets: Ticket[]
  sort: SortState<SortColumn>
  onSort: (column: SortColumn) => void
}) {
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
          <tr>
            <SortableHeader column="ticket" sort={sort} onSort={onSort}>Ticket</SortableHeader>
            <th scope="col" className="px-4 py-3">Title</th>
            <SortableHeader column="category" sort={sort} onSort={onSort}>Category</SortableHeader>
            <SortableHeader column="priority" sort={sort} onSort={onSort}>Priority</SortableHeader>
            <SortableHeader column="status" sort={sort} onSort={onSort}>Status</SortableHeader>
            <SortableHeader column="opened" sort={sort} onSort={onSort}>Opened</SortableHeader>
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
  const [priorityFilter, setPriorityFilter] = useState<TicketPriority | 'any' | 'unset'>('any')
  const [statusFilter, setStatusFilter] = useState<TicketStatus | 'any'>('any')
  const [typeFilter, setTypeFilter] = useState<TicketType | 'any'>('any')
  // null keeps the API's order: newest first.
  const [sort, setSort] = useState<SortState<SortColumn>>(null)
  const filtering = priorityFilter !== 'any' || statusFilter !== 'any' || typeFilter !== 'any'

  const shown = (tickets ?? [])
    .filter((ticket) => {
      const priorityMatches =
        priorityFilter === 'any' ||
        (priorityFilter === 'unset' ? ticket.priority === null : ticket.priority === priorityFilter)
      const statusMatches = statusFilter === 'any' || ticket.status === statusFilter
      const typeMatches = typeFilter === 'any' || ticket.type === typeFilter
      return priorityMatches && statusMatches && typeMatches
    })
    .sort((a, b) => {
      if (!sort) return 0
      const result = compareTickets(a, b, sort.column)
      return sort.direction === 'asc' ? result : -result
    })

  const clearFilters = () => {
    setPriorityFilter('any')
    setStatusFilter('any')
    setTypeFilter('any')
  }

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

      {tickets && tickets.length > 0 && (
        <div className="grid grid-cols-1 items-end gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <SelectField
            label="Priority"
            value={priorityFilter}
            onChange={(event) => setPriorityFilter(event.target.value as TicketPriority | 'any' | 'unset')}
          >
            <option value="any">Any</option>
            {(['critical', 'high', 'medium', 'low'] as TicketPriority[]).map((priority) => (
              <option key={priority} value={priority}>{PRIORITY_LABELS[priority]}</option>
            ))}
            <option value="unset">Not set</option>
          </SelectField>
          <SelectField
            label="Status"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value as TicketStatus | 'any')}
          >
            <option value="any">Any</option>
            {ALL_STATUSES.map((status) => <option key={status} value={status}>{STATUS_LABELS[status]}</option>)}
          </SelectField>
          <SelectField
            label="Type"
            value={typeFilter}
            onChange={(event) => setTypeFilter(event.target.value as TicketType | 'any')}
          >
            <option value="any">Any</option>
            <option value="incident">{TYPE_LABELS.incident}</option>
            <option value="request">{TYPE_LABELS.request}</option>
          </SelectField>
          {filtering && (
            <Button variant="secondary" onClick={clearFilters}>Clear filters</Button>
          )}
        </div>
      )}

      {tickets && tickets.length > 0 && shown.length === 0 && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
          <h2 className="text-base font-semibold text-slate-900">No tickets match these filters</h2>
          <p className="mt-1 text-sm text-slate-500">Change a filter, or clear them to see all your tickets.</p>
        </div>
      )}

      {shown.length > 0 && (
        <TicketTable tickets={shown} sort={sort} onSort={(column) => setSort((current) => nextSort(current, column))} />
      )}
    </div>
  )
}
