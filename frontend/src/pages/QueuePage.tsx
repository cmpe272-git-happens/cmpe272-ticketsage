import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'

import { listAllTickets, listQueue, ticketKeys } from '../api/tickets'
import type { Ticket, TicketPriority, TicketStatus, TicketType } from '../api/types'
import { useGroups } from '../api/useGroups'
import { useAuth } from '../auth/useAuth'
import { Alert } from '../components/ui/Alert'
import { PriorityBadge, SlaBadge, StatusBadge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { SelectField } from '../components/ui/fields'
import { Spinner } from '../components/ui/Spinner'
import { assigneeLabel, formatDateTime, PRIORITY_LABELS, STATUS_LABELS, TYPE_LABELS } from '../lib/labels'
import { isOpen } from '../lib/lifecycle'
import { slaSortKey, slaState } from '../lib/sla'

/** "all", "unrouted", "mine", or "group-<id>" (uses GET /tickets/queues/{id}). */
type View = string

function groupIdOf(view: View): number | null {
  const match = /^group-(\d+)$/.exec(view)
  return match ? Number(match[1]) : null
}

function bySlaUrgency(a: Ticket, b: Ticket): number {
  return slaSortKey(a) - slaSortKey(b) || a.created_at.localeCompare(b.created_at)
}

type SortColumn = 'ticket' | 'priority' | 'status' | 'sla' | 'opened'
type SortDirection = 'asc' | 'desc'
type SortState = { column: SortColumn; direction: SortDirection } | null

const PRIORITY_ORDER: Array<TicketPriority | null> = ['critical', 'high', 'medium', 'low', null]
const OPEN_STATUSES: TicketStatus[] = ['new', 'assigned', 'in_progress', 'escalated']

function byPriority(a: Ticket, b: Ticket): number {
  return PRIORITY_ORDER.indexOf(a.priority) - PRIORITY_ORDER.indexOf(b.priority)
}

function compareTickets(a: Ticket, b: Ticket, column: SortColumn): number {
  switch (column) {
    case 'ticket':
      return a.number.localeCompare(b.number)
    case 'priority':
      return byPriority(a, b)
    case 'status':
      return STATUS_LABELS[a.status].localeCompare(STATUS_LABELS[b.status])
    case 'sla':
      return bySlaUrgency(a, b)
    case 'opened':
      return a.created_at.localeCompare(b.created_at)
  }
}

function SortableHeader({
  children,
  column,
  sort,
  onSort,
}: {
  children: string
  column: SortColumn
  sort: SortState
  onSort: (column: SortColumn) => void
}) {
  const active = sort?.column === column
  const direction = active ? sort.direction : undefined
  return (
    <th scope="col" aria-sort={direction === 'asc' ? 'ascending' : direction === 'desc' ? 'descending' : 'none'} className="px-4 py-3">
      <button type="button" className="inline-flex items-center gap-1 hover:text-slate-900" onClick={() => onSort(column)}>
        {children}
        {active && <span aria-hidden="true">{direction === 'asc' ? '▲' : '▼'}</span>}
      </button>
    </th>
  )
}

function QueueTable({
  tickets,
  viewerId,
  sort,
  onSort,
}: {
  tickets: Ticket[]
  viewerId: number
  sort: SortState
  onSort: (column: SortColumn) => void
}) {
  const { groupName } = useGroups()
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
          <tr>
            <SortableHeader column="ticket" sort={sort} onSort={onSort}>Ticket</SortableHeader>
            <th scope="col" className="px-4 py-3">Title</th>
            <SortableHeader column="priority" sort={sort} onSort={onSort}>Priority</SortableHeader>
            <SortableHeader column="status" sort={sort} onSort={onSort}>Status</SortableHeader>
            <SortableHeader column="sla" sort={sort} onSort={onSort}>SLA</SortableHeader>
            <th scope="col" className="px-4 py-3">Group</th>
            <th scope="col" className="px-4 py-3">Assignee</th>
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
              <td className="max-w-sm px-4 py-3">
                <Link
                  to={`/tickets/${ticket.id}`}
                  className="font-medium text-slate-900 hover:text-indigo-700 hover:underline"
                >
                  {ticket.title}
                </Link>
              </td>
              <td className="whitespace-nowrap px-4 py-3">
                <PriorityBadge priority={ticket.priority} />
              </td>
              <td className="whitespace-nowrap px-4 py-3">
                <StatusBadge status={ticket.status} />
              </td>
              <td className="whitespace-nowrap px-4 py-3">
                <SlaBadge ticket={ticket} />
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                {groupName(ticket.group_id) ?? <span className="text-slate-400">Not routed</span>}
              </td>
              <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                {assigneeLabel(ticket.assignee_id, viewerId)}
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

/** Agent and admin work queue: open tickets, most urgent SLA first. */
export function QueuePage() {
  const { user } = useAuth()
  const { groups } = useGroups()
  const [searchParams, setSearchParams] = useSearchParams()
  const [priorityFilter, setPriorityFilter] = useState<TicketPriority | 'any' | 'unset'>('any')
  const [statusFilter, setStatusFilter] = useState<TicketStatus | 'any'>('any')
  const [typeFilter, setTypeFilter] = useState<TicketType | 'any'>('any')
  const [sort, setSort] = useState<SortState>(null)
  const view: View = searchParams.get('view') ?? 'all'
  const groupId = groupIdOf(view)

  const everyone = useQuery({
    queryKey: ticketKeys.everyone,
    queryFn: listAllTickets,
    enabled: groupId === null,
  })
  const queue = useQuery({
    queryKey: ticketKeys.queue(groupId ?? 0),
    queryFn: () => listQueue(groupId!),
    enabled: groupId !== null,
  })
  const active = groupId === null ? everyone : queue

  const tickets = (active.data ?? [])
    .filter((ticket) => {
      if (!isOpen(ticket.status)) return false
      if (view === 'unrouted') return ticket.group_id === null
      if (view === 'mine') return ticket.assignee_id === user!.id
      return true
    })
    .filter((ticket) => {
      const priorityMatches =
        priorityFilter === 'any' ||
        (priorityFilter === 'unset' ? ticket.priority === null : ticket.priority === priorityFilter)
      const statusMatches = statusFilter === 'any' || ticket.status === statusFilter
      const typeMatches = typeFilter === 'any' || ticket.type === typeFilter
      return priorityMatches && statusMatches && typeMatches
    })
    .sort((a, b) => {
      if (!sort) return bySlaUrgency(a, b)
      const result = compareTickets(a, b, sort.column)
      return sort.direction === 'asc' ? result : -result
    })

  const updateSort = (column: SortColumn) => {
    setSort((current) =>
      current?.column === column
        ? { column, direction: current.direction === 'asc' ? 'desc' : 'asc' }
        : { column, direction: 'asc' },
    )
  }

  const clearFilters = () => {
    setPriorityFilter('any')
    setStatusFilter('any')
    setTypeFilter('any')
  }

  const breached = tickets.filter((t) => slaState(t).kind === 'breached').length
  const dueSoon = tickets.filter((t) => slaState(t).kind === 'due_soon').length

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Queue</h1>
          <p className="mt-1 text-sm text-slate-500">Open tickets, most urgent SLA first.</p>
        </div>
        <div className="grid w-full grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <SelectField
            label="Show"
            value={view}
            onChange={(event) => setSearchParams(event.target.value === 'all' ? {} : { view: event.target.value })}
          >
            <option value="all">All open tickets</option>
            <option value="unrouted">Not routed to a group</option>
            <option value="mine">Assigned to me</option>
            <optgroup label="Support group queues">
              {groups.map((group) => (
                <option key={group.id} value={`group-${group.id}`}>
                  {group.name}
                </option>
              ))}
            </optgroup>
          </SelectField>
          <SelectField label="Priority" value={priorityFilter} onChange={(event) => setPriorityFilter(event.target.value as TicketPriority | 'any' | 'unset')}>
            <option value="any">Any</option>
            {(['critical', 'high', 'medium', 'low'] as TicketPriority[]).map((priority) => (
              <option key={priority} value={priority}>{PRIORITY_LABELS[priority]}</option>
            ))}
            <option value="unset">Not set</option>
          </SelectField>
          <SelectField label="Status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as TicketStatus | 'any')}>
            <option value="any">Any</option>
            {OPEN_STATUSES.map((status) => <option key={status} value={status}>{STATUS_LABELS[status]}</option>)}
          </SelectField>
          <SelectField label="Type" value={typeFilter} onChange={(event) => setTypeFilter(event.target.value as TicketType | 'any')}>
            <option value="any">Any</option>
            <option value="incident">{TYPE_LABELS.incident}</option>
            <option value="request">{TYPE_LABELS.request}</option>
          </SelectField>
          {(priorityFilter !== 'any' || statusFilter !== 'any' || typeFilter !== 'any') && (
            <Button variant="secondary" onClick={clearFilters}>Clear filters</Button>
          )}
        </div>
      </div>

      {active.isSuccess && (
        <output className="block text-sm text-slate-600">
          <strong className="font-semibold text-slate-900">{tickets.length}</strong> open
          {breached > 0 && (
            <>
              {' · '}
              <strong className="font-semibold text-red-700">{breached}</strong> SLA breached
            </>
          )}
          {dueSoon > 0 && (
            <>
              {' · '}
              <strong className="font-semibold text-amber-800">{dueSoon}</strong> due soon
            </>
          )}
        </output>
      )}

      {active.isPending && <Spinner label="Loading the queue" />}

      {active.isError && (
        <Alert
          tone="error"
          action={
            <Button variant="secondary" onClick={() => active.refetch()}>
              Try again
            </Button>
          }
        >
          Could not load the queue. {active.error.message}
        </Alert>
      )}

      {active.isSuccess && tickets.length === 0 && (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
          <h2 className="text-base font-semibold text-slate-900">Nothing in this queue</h2>
          <p className="mt-1 text-sm text-slate-500">No open tickets match this view.</p>
        </div>
      )}

      {tickets.length > 0 && <QueueTable tickets={tickets} viewerId={user!.id} sort={sort} onSort={updateSort} />}
    </div>
  )
}
