import type { TicketPriority, TicketStatus } from '../../api/types'
import { PRIORITY_LABELS, STATUS_LABELS } from '../../lib/labels'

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
