import { useMutation, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router'

import { recordSolved } from '../api/kb'
import { createTicket, ticketKeys } from '../api/tickets'
import type { Ticket, TicketCategory, TicketCreate, TicketPriority, TicketType } from '../api/types'
import { useAuth } from '../auth/useAuth'
import { SelfServiceSuggestion } from '../components/tickets/SelfServiceSuggestion'
import { DuplicateWarning } from '../components/tickets/SimilarTickets'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { buttonClasses } from '../components/ui/buttonClasses'
import { SelectField, TextAreaField, TextField } from '../components/ui/fields'
import { CATEGORY_LABELS, PRIORITY_LABELS } from '../lib/labels'

const TITLE_MIN = 5
const TITLE_MAX = 200
const DESCRIPTION_MIN = 10

const typeOptions: Array<{ value: TicketType; title: string; description: string }> = [
  { value: 'incident', title: 'Something is broken', description: 'Report an incident' },
  { value: 'request', title: 'I need something', description: 'Make a service request' },
]

interface FormState {
  type: TicketType
  title: string
  description: string
  category: TicketCategory | ''
  priority: TicketPriority | ''
}

type FieldErrors = Partial<Record<'title' | 'description', string>>

function validate(form: FormState): FieldErrors {
  const errors: FieldErrors = {}
  const title = form.title.trim()
  if (!title) errors.title = 'Give your ticket a short title.'
  else if (title.length < TITLE_MIN) errors.title = `Use at least ${TITLE_MIN} characters.`
  else if (title.length > TITLE_MAX) errors.title = `Keep it under ${TITLE_MAX} characters.`
  if (form.description.trim().length < DESCRIPTION_MIN) {
    errors.description = 'Describe the problem in a sentence or two, so the team can help faster.'
  }
  return errors
}

export function NewTicketPage() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const [form, setForm] = useState<FormState>({
    type: 'incident',
    title: '',
    description: '',
    category: '',
    priority: '',
  })
  const [errors, setErrors] = useState<FieldErrors>({})

  const mutation = useMutation({
    mutationFn: (ticket: TicketCreate) => createTicket(ticket),
    onSuccess: (ticket) => {
      // Show the new ticket right away instead of the cached list, then refetch to confirm.
      queryClient.setQueryData<Ticket[]>(ticketKeys.mine, (current) =>
        current ? [ticket, ...current] : current,
      )
      void queryClient.invalidateQueries({ queryKey: ticketKeys.all })
      navigate('/tickets', { state: { created: ticket.number } })
    },
  })

  // Look for a self-service answer once the description says enough to search on.
  const description = form.description.trim()
  const suggestText = description.length >= DESCRIPTION_MIN ? `${form.title.trim()}\n\n${description}` : ''

  function update<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }))
    setErrors((current) => ({ ...current, [key]: undefined }))
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const found = validate(form)
    setErrors(found)
    if (Object.keys(found).length > 0) return

    mutation.mutate({
      type: form.type,
      title: form.title.trim(),
      description: form.description.trim(),
      category: form.category || null,
      priority: form.priority || null,
    })
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">New ticket</h1>
        <p className="mt-1 text-sm text-slate-500">
          Tell us what is going on. TicketSage routes it to the right support team.
        </p>
      </div>

      <form
        noValidate
        onSubmit={handleSubmit}
        className="space-y-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        {mutation.isError && (
          <Alert tone="error">Could not submit your ticket. {mutation.error.message}</Alert>
        )}

        <fieldset>
          <legend className="text-sm font-medium text-slate-700">What do you need help with?</legend>
          <div className="mt-2 grid gap-3 sm:grid-cols-2">
            {typeOptions.map((option) => (
              <label
                key={option.value}
                className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3 ${
                  form.type === option.value
                    ? 'border-indigo-500 bg-indigo-50 ring-1 ring-indigo-500'
                    : 'border-slate-300 hover:bg-slate-50'
                }`}
              >
                <input
                  type="radio"
                  name="type"
                  value={option.value}
                  checked={form.type === option.value}
                  onChange={() => update('type', option.value)}
                  className="mt-0.5 accent-indigo-600"
                />
                <span className="text-sm font-medium text-slate-900">
                  {option.title}
                  <span className="block text-xs font-normal text-slate-500">{option.description}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <TextField
          label="Title"
          placeholder={
            form.type === 'incident' ? 'e.g. VPN not connecting after password change' : 'e.g. Need access to Salesforce'
          }
          value={form.title}
          maxLength={TITLE_MAX}
          onChange={(event) => update('title', event.target.value)}
          error={errors.title}
        />

        <TextAreaField
          label="Description"
          rows={5}
          hint="What happened, when it started, and any error messages you saw."
          value={form.description}
          onChange={(event) => update('description', event.target.value)}
          error={errors.description}
        />

        <DuplicateWarning title={form.title} description={form.description} ownTickets={user?.role === 'employee'} />

        <SelfServiceSuggestion
          text={suggestText}
          onSolved={(docIds) => {
            // Counted for the deflection rate (#186). Never blocks or shows an error.
            recordSolved(docIds).catch(() => undefined)
            navigate('/tickets', { state: { selfServed: true } })
          }}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label="Category (optional)"
            hint="Not sure? Leave it and TicketSage will suggest one."
            value={form.category}
            onChange={(event) => update('category', event.target.value as FormState['category'])}
          >
            <option value="">Let TicketSage decide</option>
            {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </SelectField>

          <SelectField
            label="Priority (optional)"
            hint="How badly does this block your work?"
            value={form.priority}
            onChange={(event) => update('priority', event.target.value as FormState['priority'])}
          >
            <option value="">Let TicketSage decide</option>
            {Object.entries(PRIORITY_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </SelectField>
        </div>

        <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-5">
          <Link to="/tickets" className={buttonClasses('ghost')}>
            Cancel
          </Link>
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? 'Submitting…' : 'Submit ticket'}
          </Button>
        </div>
      </form>
    </div>
  )
}
