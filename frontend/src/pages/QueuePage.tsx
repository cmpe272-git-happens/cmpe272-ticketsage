import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'

import { listAllTickets, listQueue, ticketKeys } from '../api/tickets'
import type { Ticket } from '../api/types'
import { useGroups } from '../api/useGroups'
import { useAuth } from '../auth/useAuth'
import { Alert } from '../components/ui/Alert'
import { PriorityBadge, SlaBadge, StatusBadge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { SelectField } from '../components/ui/fields'
import { Spinner } from '../components/ui/Spinner'
import { assigneeLabel, formatDateTime, TYPE_LABELS } from '../lib/labels'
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

function QueueTable({ tickets, viewerId }: { tickets: Ticket[]; viewerId: number }) {
  const { groupName } = useGroups()
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
          <tr>
            <th scope="col" className="px-4 py-3">Ticket</th>
            <th scope="col" className="px-4 py-3">Title</th>
            <th scope="col" className="px-4 py-3">Priority</th>
            <th scope="col" className="px-4 py-3">Status</th>
            <th scope="col" className="px-4 py-3">SLA</th>
            <th scope="col" className="px-4 py-3">Group</th>
            <th scope="col" className="px-4 py-3">Assignee</th>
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
                {assigneeLabel(ticket.assignee_id, viewerId, ticket.assignee_name)}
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
    .sort(bySlaUrgency)

  const breached = tickets.filter((t) => slaState(t).kind === 'breached').length
  const dueSoon = tickets.filter((t) => slaState(t).kind === 'due_soon').length

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Queue</h1>
          <p className="mt-1 text-sm text-slate-500">Open tickets, most urgent SLA first.</p>
        </div>
        <div className="w-full sm:w-72">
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

      {tickets.length > 0 && <QueueTable tickets={tickets} viewerId={user!.id} />}
    </div>
  )
}
