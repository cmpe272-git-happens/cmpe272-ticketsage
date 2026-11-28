import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'

import { ApiError } from '../api/client'
import { getTicket, ticketKeys } from '../api/tickets'
import { useGroups } from '../api/useGroups'
import { useAuth } from '../auth/useAuth'
import { AIPanel } from '../components/tickets/AIPanel'
import { ApprovalPanel } from '../components/tickets/ApprovalPanel'
import { CommentThread } from '../components/tickets/CommentThread'
import { PossibleDuplicates } from '../components/tickets/SimilarTickets'
import { TicketActions } from '../components/tickets/TicketActions'
import { Alert } from '../components/ui/Alert'
import { PriorityBadge, SlaBadge, StatusBadge, WorkflowBadge } from '../components/ui/Badge'
import { Spinner } from '../components/ui/Spinner'
import { assigneeLabel, CATEGORY_LABELS, formatDateTime, TYPE_LABELS } from '../lib/labels'
import { isSupportStaff } from '../lib/lifecycle'
import { hasApproval } from '../lib/workflow'

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 py-2">
      <dt className="text-sm text-slate-500">{label}</dt>
      <dd className="text-right text-sm font-medium text-slate-900">{children}</dd>
    </div>
  )
}

export function TicketDetailPage() {
  const { id } = useParams()
  const ticketId = Number(id)
  const { user } = useAuth()
  const { groupName } = useGroups()
  const staff = isSupportStaff(user!.role)
  const back = staff ? { to: '/queue', label: 'Back to queue' } : { to: '/tickets', label: 'Back to my tickets' }

  const query = useQuery({
    queryKey: ticketKeys.detail(ticketId),
    queryFn: () => getTicket(ticketId),
    enabled: Number.isInteger(ticketId),
  })
  const ticket = query.data

  const backLink = (
    <Link to={back.to} className="text-sm font-medium text-indigo-700 hover:underline">
      ← {back.label}
    </Link>
  )

  if (!Number.isInteger(ticketId) || (query.error instanceof ApiError && query.error.status === 404)) {
    return (
      <div className="space-y-4">
        {backLink}
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-12 text-center shadow-sm">
          <h1 className="text-lg font-semibold text-slate-900">Ticket not found</h1>
          <p className="mt-1 text-sm text-slate-500">It may not exist, or you may not have access to it.</p>
        </div>
      </div>
    )
  }

  if (query.isError) {
    return (
      <div className="space-y-4">
        {backLink}
        <Alert tone="error">Could not load this ticket. {query.error.message}</Alert>
      </div>
    )
  }

  if (!ticket) return <Spinner label="Loading the ticket" />

  return (
    <div className="space-y-6">
      <div className="space-y-3">
        {backLink}
        <div>
          <p className="font-mono text-sm font-medium text-slate-500">
            {ticket.number} · {TYPE_LABELS[ticket.type]}
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight text-slate-900">{ticket.title}</h1>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <StatusBadge status={ticket.status} />
            <PriorityBadge priority={ticket.priority} />
            <SlaBadge ticket={ticket} />
            {hasApproval(ticket) && <WorkflowBadge status={ticket.workflow_status} />}
            {user!.role === 'admin' && (
              <Link
                to={`/audit?ticket=${encodeURIComponent(ticket.number)}`}
                className="ml-auto text-sm font-medium text-indigo-700 hover:underline"
              >
                View audit trail
              </Link>
            )}
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <section aria-labelledby="description-heading" className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 id="description-heading" className="text-sm font-semibold text-slate-900">
              Description
            </h2>
            <p className="mt-2 whitespace-pre-wrap text-sm text-slate-800">{ticket.description}</p>
          </section>

          {staff && <AIPanel ticket={ticket} user={user!} />}

          {staff && <PossibleDuplicates ticket={ticket} />}

          <CommentThread ticket={ticket} user={user!} />
        </div>

        <aside className="space-y-6">
          <section aria-labelledby="details-heading" className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 id="details-heading" className="text-sm font-semibold text-slate-900">
              Details
            </h2>
            <dl className="mt-2 divide-y divide-slate-100">
              <Field label="Category">
                {ticket.category ? CATEGORY_LABELS[ticket.category] : <span className="text-slate-400">Not set</span>}
              </Field>
              <Field label="Support group">
                {groupName(ticket.group_id) ?? <span className="text-slate-400">Not routed</span>}
              </Field>
              <Field label="Assignee">{assigneeLabel(ticket.assignee_id, user!.id)}</Field>
              <Field label="Requester">
                {ticket.requester_id === user!.id ? 'You' : `Employee #${ticket.requester_id}`}
              </Field>
              <Field label="SLA due">
                {ticket.sla_due_at ? formatDateTime(ticket.sla_due_at) : <span className="text-slate-400">—</span>}
              </Field>
              <Field label="Opened">{formatDateTime(ticket.created_at)}</Field>
              {ticket.resolved_at && <Field label="Resolved">{formatDateTime(ticket.resolved_at)}</Field>}
              {ticket.closed_at && <Field label="Closed">{formatDateTime(ticket.closed_at)}</Field>}
            </dl>
          </section>

          {hasApproval(ticket) && <ApprovalPanel ticket={ticket} user={user!} />}

          {staff && <TicketActions ticket={ticket} user={user!} />}
        </aside>
      </div>
    </div>
  )
}
