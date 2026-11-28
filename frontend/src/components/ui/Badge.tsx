import type { Ticket, TicketPriority, TicketStatus, WorkflowStatus } from '../../api/types'
import { formatDateTime, PRIORITY_LABELS, STATUS_LABELS } from '../../lib/labels'
import { formatDuration, slaState } from '../../lib/sla'
import { WORKFLOW_LABELS } from '../../lib/workflow'

const pill = 'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset'

const statusStyles: Record<TicketStatus, string> = {
  new: 'bg-sky-50 text-sky-700 ring-sky-600/20',
  assigned: 'bg-violet-50 text-violet-700 ring-violet-600/20',
  in_progress: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  resolved: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  closed: 'bg-slate-100 text-slate-600 ring-slate-500/20',
  escalated: 'bg-red-50 text-red-700 ring-red-600/20',
}

const priorityStyles: Record<TicketPriority, string> = {
  low: 'bg-slate-50 text-slate-600 ring-slate-500/20',
  medium: 'bg-blue-50 text-blue-700 ring-blue-600/20',
  high: 'bg-orange-50 text-orange-700 ring-orange-600/20',
  critical: 'bg-red-50 text-red-700 ring-red-600/20',
}

export function StatusBadge({ status }: { status: TicketStatus }) {
  return <span className={`${pill} ${statusStyles[status]}`}>{STATUS_LABELS[status]}</span>
}

/** A null priority means AI triage has not run yet. */
export function PriorityBadge({ priority }: { priority: TicketPriority | null }) {
  if (!priority) {
    return <span className={`${pill} bg-white text-slate-500 ring-slate-300`}>Pending triage</span>
  }
  return <span className={`${pill} ${priorityStyles[priority]}`}>{PRIORITY_LABELS[priority]}</span>
}

type SlaTicket = Pick<Ticket, 'status' | 'sla_due_at' | 'created_at' | 'resolved_at' | 'closed_at'>

/** SLA resolution target: on track, due soon, breached, or met/missed once resolved. */
export function SlaBadge({ ticket }: { ticket: SlaTicket }) {
  const sla = slaState(ticket)
  const title = ticket.sla_due_at ? `SLA due ${formatDateTime(ticket.sla_due_at)}` : undefined

  switch (sla.kind) {
    case 'none':
      return <span className="text-xs text-slate-400">No SLA yet</span>
    case 'met':
      return (
        <span title={title} className={`${pill} bg-emerald-50 text-emerald-700 ring-emerald-600/20`}>
          SLA met
        </span>
      )
    case 'missed':
      return (
        <span title={title} className={`${pill} bg-slate-100 text-slate-600 ring-slate-500/20`}>
          SLA missed
        </span>
      )
    case 'on_track':
      return (
        <span title={title} className={`${pill} bg-white text-slate-600 ring-slate-300`}>
          Due in {formatDuration(sla.remainingMs)}
        </span>
      )
    case 'due_soon':
      return (
        <span title={title} className={`${pill} bg-amber-50 text-amber-800 ring-amber-600/30`}>
          Due soon · {formatDuration(sla.remainingMs)}
        </span>
      )
    case 'breached':
      return (
        <span title={title} className={`${pill} bg-red-600 text-white ring-red-600`}>
          SLA breached · {formatDuration(sla.overdueMs)} over
        </span>
      )
  }
}

const workflowStyles: Record<WorkflowStatus, string> = {
  not_required: 'bg-slate-50 text-slate-600 ring-slate-500/20',
  awaiting_approval: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  fallback_pending: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  escalated: 'bg-red-50 text-red-700 ring-red-600/20',
  approved: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  rejected: 'bg-slate-100 text-slate-700 ring-slate-500/20',
  fulfilled: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  closed: 'bg-slate-100 text-slate-600 ring-slate-500/20',
}

/** Manager approval of a service request. Shown only for requests that have one. */
export function WorkflowBadge({ status }: { status: WorkflowStatus }) {
  return <span className={`${pill} ${workflowStyles[status]}`}>{WORKFLOW_LABELS[status]}</span>
}
