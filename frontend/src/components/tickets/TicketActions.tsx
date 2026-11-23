import { type FormEvent, useState } from 'react'

import type { Ticket, TicketCategory, TicketPriority, User } from '../../api/types'
import { useGroups } from '../../api/useGroups'
import { CATEGORY_LABELS, PRIORITY_LABELS } from '../../lib/labels'
import { ALLOWED_TRANSITIONS, canTransition, isOpen, transitionLabel } from '../../lib/lifecycle'
import { Alert } from '../ui/Alert'
import { Button } from '../ui/Button'
import { SelectField } from '../ui/fields'
import { useUpdateTicket } from './useUpdateTicket'

interface TriageValues {
  category: TicketCategory | ''
  priority: TicketPriority | ''
  group: string
}

function triageValues(ticket: Ticket): TriageValues {
  return {
    category: ticket.category ?? '',
    priority: ticket.priority ?? '',
    group: ticket.group_id === null ? '' : String(ticket.group_id),
  }
}

/** Manual triage: set category, priority and support group (e.g. when the AI failed). */
function TriageForm({ ticket }: { ticket: Ticket }) {
  const { groups } = useGroups()
  const update = useUpdateTicket(ticket.id)
  const initial = triageValues(ticket)
  const [values, setValues] = useState(initial)
  const dirty = JSON.stringify(values) !== JSON.stringify(initial)

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    update.mutate({
      category: values.category || null,
      priority: values.priority || null,
      group_id: values.group ? Number(values.group) : null,
    })
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3" aria-label="Triage">
      <h3 className="text-sm font-semibold text-slate-900">Triage</h3>
      {update.isError && <Alert tone="error">{update.error.message}</Alert>}
      <SelectField
        label="Category"
        value={values.category}
        onChange={(event) => setValues({ ...values, category: event.target.value as TriageValues['category'] })}
      >
        <option value="">Not set</option>
        {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </SelectField>
      <SelectField
        label="Priority"
        value={values.priority}
        onChange={(event) => setValues({ ...values, priority: event.target.value as TriageValues['priority'] })}
      >
        <option value="">Not set</option>
        {Object.entries(PRIORITY_LABELS).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </SelectField>
      <SelectField
        label="Support group"
        value={values.group}
        onChange={(event) => setValues({ ...values, group: event.target.value })}
      >
        <option value="">Not routed</option>
        {groups.map((group) => (
          <option key={group.id} value={group.id}>
            {group.name}
          </option>
        ))}
      </SelectField>
      <Button type="submit" variant="secondary" className="w-full" disabled={!dirty || update.isPending}>
        {update.isPending ? 'Saving…' : 'Save triage'}
      </Button>
    </form>
  )
}

/** Status buttons (only the transitions the lifecycle allows), assignment and triage. */
export function TicketActions({ ticket, user }: { ticket: Ticket; user: User }) {
  const update = useUpdateTicket(ticket.id)
  // "assigned" is reached through "Assign to me", which also sets the assignee.
  const transitions = ALLOWED_TRANSITIONS[ticket.status].filter((status) => status !== 'assigned')
  const canTakeOver = isOpen(ticket.status) && ticket.assignee_id !== user.id

  function assignToMe() {
    update.mutate({
      assignee_id: user.id,
      ...(canTransition(ticket.status, 'assigned') ? { status: 'assigned' as const } : {}),
    })
  }

  return (
    <section aria-labelledby="actions-heading" className="space-y-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="space-y-3">
        <h2 id="actions-heading" className="text-sm font-semibold text-slate-900">
          Actions
        </h2>
        {update.isError && <Alert tone="error">{update.error.message}</Alert>}
        {transitions.length === 0 && !canTakeOver ? (
          <p className="text-sm text-slate-500">This ticket is closed. No further changes.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {canTakeOver && (
              <Button onClick={assignToMe} disabled={update.isPending}>
                Assign to me
              </Button>
            )}
            {transitions.map((status, index) => (
              <Button
                key={status}
                variant={index === 0 && !canTakeOver ? 'primary' : 'secondary'}
                onClick={() => update.mutate({ status })}
                disabled={update.isPending}
              >
                {transitionLabel(ticket.status, status)}
              </Button>
            ))}
          </div>
        )}
      </div>

      {isOpen(ticket.status) && (
        <div className="border-t border-slate-100 pt-5">
          {/* Remount after a save so the form starts from the saved values. */}
          <TriageForm key={`${ticket.category}-${ticket.priority}-${ticket.group_id}`} ticket={ticket} />
        </div>
      )}
    </section>
  )
}
