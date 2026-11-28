import type { Ticket, User } from '../../api/types'
import { awaitsApproval, WORKFLOW_HELP } from '../../lib/workflow'
import { WorkflowBadge } from '../ui/Badge'
import { ApprovalForm } from './ApprovalForm'

/**
 * Manager approval of a service request, on its ticket page. Everyone who can see the ticket
 * sees where the approval stands; an admin (IT manager) can decide it here too.
 */
export function ApprovalPanel({ ticket, user }: { ticket: Ticket; user: User }) {
  return (
    <section aria-labelledby="approval-heading" className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="approval-heading" className="text-sm font-semibold text-slate-900">
          Manager approval
        </h2>
        <WorkflowBadge status={ticket.workflow_status} />
      </div>
      <p className="mt-2 text-sm text-slate-600">{WORKFLOW_HELP[ticket.workflow_status]}</p>
      {user.role === 'admin' && awaitsApproval(ticket) && (
        <div className="mt-4">
          <ApprovalForm ticket={ticket} />
        </div>
      )}
    </section>
  )
}
