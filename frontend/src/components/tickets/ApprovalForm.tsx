import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { decideApproval, ticketKeys } from '../../api/tickets'
import type { ApprovalRequest, Ticket } from '../../api/types'
import { Alert } from '../ui/Alert'
import { Button } from '../ui/Button'
import { TextAreaField } from '../ui/fields'

const NOTE_MAX = 2000

/**
 * Approve or reject a service request (#59; POST /tickets/{id}/approval, admins only). The note
 * is required: it completes the Camunda approval task and is kept in the audit log.
 */
export function ApprovalForm({ ticket }: { ticket: Ticket }) {
  const queryClient = useQueryClient()
  const [note, setNote] = useState('')
  const [error, setError] = useState<string>()

  const mutation = useMutation({
    mutationFn: (request: ApprovalRequest) => decideApproval(ticket.id, request),
    onSuccess: (updated) => {
      // Show the decision at once on this ticket and in the approvals list, then refetch.
      queryClient.setQueryData(ticketKeys.detail(ticket.id), updated)
      queryClient.setQueryData<Ticket[]>(ticketKeys.everyone, (list) =>
        list?.map((t) => (t.id === updated.id ? updated : t)),
      )
      void queryClient.invalidateQueries({ queryKey: ticketKeys.all })
      void queryClient.invalidateQueries({ queryKey: ['audit'] })
    },
  })

  function decide(decision: ApprovalRequest['decision']) {
    const text = note.trim()
    if (!text) {
      setError('Add a note for the record, such as why the request is approved or rejected.')
      return
    }
    mutation.mutate({ decision, note: text })
  }

  return (
    <form aria-label={`Decision on ${ticket.number}`} onSubmit={(event) => event.preventDefault()} className="space-y-3">
      {mutation.isError && <Alert tone="error">Could not save the decision. {mutation.error.message}</Alert>}
      <TextAreaField
        label="Note for the record"
        rows={2}
        maxLength={NOTE_MAX}
        hint="Required. It is kept in the audit log with your decision."
        value={note}
        onChange={(event) => {
          setNote(event.target.value)
          setError(undefined)
        }}
        error={error}
      />
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => decide('approve')} disabled={mutation.isPending}>
          {mutation.isPending && mutation.variables?.decision === 'approve' ? 'Approving…' : 'Approve'}
        </Button>
        <Button variant="secondary" onClick={() => decide('reject')} disabled={mutation.isPending}>
          {mutation.isPending && mutation.variables?.decision === 'reject' ? 'Rejecting…' : 'Reject'}
        </Button>
      </div>
    </form>
  )
}
