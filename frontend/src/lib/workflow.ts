/** Labels and rules for service-request approval (the Camunda workflow or its in-app fallback). */

import type { Ticket, WorkflowStatus } from '../api/types'

export const WORKFLOW_LABELS: Record<WorkflowStatus, string> = {
  not_required: 'No approval needed',
  awaiting_approval: 'Awaiting approval',
  fallback_pending: 'Awaiting approval',
  escalated: 'Approval overdue',
  approved: 'Approved',
  rejected: 'Rejected',
  fulfilled: 'Approved and fulfilled',
  closed: 'Workflow closed',
}

/** One sentence for the requester and the support team. */
export const WORKFLOW_HELP: Record<WorkflowStatus, string> = {
  not_required: '',
  awaiting_approval: 'An IT manager needs to approve this request before it is fulfilled.',
  fallback_pending:
    'An IT manager needs to approve this request. The workflow engine was unavailable, so TicketSage tracks the approval itself.',
  escalated: 'This request has waited too long for approval and was escalated to the IT managers.',
  approved: 'An IT manager approved this request.',
  rejected: 'An IT manager rejected this request.',
  fulfilled: 'An IT manager approved this request and it has been fulfilled.',
  closed: 'The approval workflow for this request has finished.',
}

const WAITING: WorkflowStatus[] = ['awaiting_approval', 'fallback_pending', 'escalated']

/** A service request a manager still has to approve or reject. */
export function awaitsApproval(ticket: Pick<Ticket, 'type' | 'workflow_status'>): boolean {
  return ticket.type === 'request' && WAITING.includes(ticket.workflow_status)
}

/** A service request with an approval workflow (anything but "not_required"). */
export function hasApproval(ticket: Pick<Ticket, 'type' | 'workflow_status'>): boolean {
  return ticket.type === 'request' && ticket.workflow_status !== 'not_required'
}
