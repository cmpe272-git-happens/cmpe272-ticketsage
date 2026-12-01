import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, type ReactNode, useState } from 'react'

import { acceptAISuggestion, getAISuggestion, overrideAISuggestion } from '../../api/ai'
import { ticketKeys } from '../../api/tickets'
import type { AISuggestion, Ticket, TicketCategory, TicketPriority, User } from '../../api/types'
import { useGroups } from '../../api/useGroups'
import { AI_REASON_LABELS, CATEGORY_LABELS, formatDateTime, PRIORITY_LABELS } from '../../lib/labels'
import { Alert } from '../ui/Alert'
import { PriorityBadge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { SelectField, TextAreaField } from '../ui/fields'
import { Spinner } from '../ui/Spinner'
import { AIFeedback } from './AIFeedback'

/** How often to ask again while the AI is still working on a ticket. */
const PENDING_POLL_MS = 2000

function Shell({ children }: { children: ReactNode }) {
  return (
    <section
      aria-labelledby="ai-heading"
      className="space-y-4 rounded-xl border border-indigo-200 bg-gradient-to-b from-indigo-50/70 to-white p-5 shadow-sm"
    >
      <div>
        <h2 id="ai-heading" className="flex items-center gap-2 text-base font-semibold text-slate-900">
          <span aria-hidden="true" className="rounded bg-indigo-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
            AI
          </span>
          AI triage
        </h2>
        <p className="mt-0.5 text-xs text-slate-500">Suggested by TicketSage AI from the knowledge base. You decide.</p>
      </div>
      {children}
    </section>
  )
}

function OverrideForm({
  suggestion,
  pending,
  onCancel,
  onSubmit,
}: {
  suggestion: AISuggestion
  pending: boolean
  onCancel: () => void
  onSubmit: (values: { category: TicketCategory; priority: TicketPriority; support_group_id: number; note?: string }) => void
}) {
  const { groups } = useGroups()
  const ai = suggestion.classification!
  const [category, setCategory] = useState<TicketCategory>(ai.category)
  const [priority, setPriority] = useState<TicketPriority>(ai.priority)
  const [groupId, setGroupId] = useState(ai.support_group.id)
  const [note, setNote] = useState('')

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSubmit({ category, priority, support_group_id: groupId, note: note.trim() || undefined })
  }

  return (
    <form onSubmit={handleSubmit} aria-label="Override AI suggestion" className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <SelectField label="Category" value={category} onChange={(e) => setCategory(e.target.value as TicketCategory)}>
          {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <SelectField label="Priority" value={priority} onChange={(e) => setPriority(e.target.value as TicketPriority)}>
          {Object.entries(PRIORITY_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <SelectField label="Support group" value={groupId} onChange={(e) => setGroupId(Number(e.target.value))}>
          {groups.map((group) => (
            <option key={group.id} value={group.id}>
              {group.name}
            </option>
          ))}
        </SelectField>
      </div>
      <TextAreaField
        label="Why are you overriding? (optional)"
        rows={2}
        maxLength={500}
        hint="Saved in the audit log next to the AI's original answer."
        value={note}
        onChange={(e) => setNote(e.target.value)}
      />
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={pending}>
          {pending ? 'Applying…' : 'Apply override'}
        </Button>
      </div>
    </form>
  )
}

function Suggestion({ suggestion, ticket, user }: { suggestion: AISuggestion; ticket: Ticket; user: User }) {
  const queryClient = useQueryClient()
  const [overriding, setOverriding] = useState(false)
  const ai = suggestion.classification!

  /** Show the decision and the ticket's new values right away, then refetch to confirm. */
  const onDecided = (updated: AISuggestion, applied: Pick<Ticket, 'category' | 'priority' | 'group_id'>) => {
    queryClient.setQueryData(ticketKeys.ai(ticket.id), updated)
    queryClient.setQueryData<Ticket>(ticketKeys.detail(ticket.id), (current) => current && { ...current, ...applied })
    setOverriding(false)
    void queryClient.invalidateQueries({ queryKey: ticketKeys.all })
  }
  const accept = useMutation({
    mutationFn: () => acceptAISuggestion(ticket.id, suggestion.id),
    onSuccess: (updated) =>
      onDecided(updated, { category: ai.category, priority: ai.priority, group_id: ai.support_group.id }),
  })
  const override = useMutation({
    mutationFn: (values: Parameters<typeof overrideAISuggestion>[1]) => overrideAISuggestion(ticket.id, values),
    onSuccess: (updated, values) =>
      onDecided(updated, { category: values.category, priority: values.priority, group_id: values.support_group_id }),
  })
  const failure = accept.error ?? override.error
  const busy = accept.isPending || override.isPending

  return (
    <div className="space-y-4">
      {suggestion.status === 'needs_review' && suggestion.status_reason && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <strong className="font-semibold">Needs review.</strong> {AI_REASON_LABELS[suggestion.status_reason]} Check it
          before accepting.
        </div>
      )}

      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div>
          <dt className="text-xs font-medium text-slate-500">Category</dt>
          <dd className="mt-1 text-sm font-medium text-slate-900">{CATEGORY_LABELS[ai.category]}</dd>
        </div>
        <div>
          <dt className="text-xs font-medium text-slate-500">Priority</dt>
          <dd className="mt-1">
            <PriorityBadge priority={ai.priority} />
          </dd>
        </div>
        <div>
          <dt className="text-xs font-medium text-slate-500">Support group</dt>
          <dd className="mt-1 text-sm font-medium text-slate-900">{ai.support_group.name}</dd>
        </div>
        <div>
          <dt className="text-xs font-medium text-slate-500">Confidence</dt>
          <dd className="mt-1 text-sm font-medium text-slate-900">{Math.round(ai.confidence * 100)}%</dd>
        </div>
      </dl>

      {suggestion.resolution && (
        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-slate-900">Suggested fix</h3>
          <p className="text-sm text-slate-800">{suggestion.resolution.answer}</p>
          <ul aria-label="Sources" className="space-y-1">
            {suggestion.resolution.sources.map((source) => (
              <li key={`${source.doc_id}-${source.section}`} className="text-xs text-slate-600">
                <span className="font-mono font-medium text-indigo-700">{source.doc_id}</span> {source.title} ›{' '}
                {source.section} <span className="text-slate-400">({Math.round(source.score * 100)}% match)</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {failure && <Alert tone="error">{failure.message}</Alert>}

      {suggestion.decision ? (
        <p className="rounded-lg bg-slate-100 px-3 py-2 text-sm text-slate-700">
          <strong className="font-semibold">{suggestion.decision === 'accepted' ? 'Accepted' : 'Overridden'}</strong> by{' '}
          {suggestion.decided_by === user.id ? 'you' : `Agent #${suggestion.decided_by}`}
          {suggestion.decided_at && <> on {formatDateTime(suggestion.decided_at)}</>}.
        </p>
      ) : overriding ? (
        <OverrideForm
          suggestion={suggestion}
          pending={override.isPending}
          onCancel={() => setOverriding(false)}
          onSubmit={(values) => override.mutate({ suggestion_id: suggestion.id, ...values })}
        />
      ) : (
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => accept.mutate()} disabled={busy}>
            {accept.isPending ? 'Accepting…' : 'Accept suggestion'}
          </Button>
          <Button variant="secondary" onClick={() => setOverriding(true)} disabled={busy}>
            Override
          </Button>
        </div>
      )}

      <AIFeedback suggestion={suggestion} />

      {suggestion.model && (
        <p className="text-[11px] text-slate-400">
          {suggestion.model} · {suggestion.prompt_version}
        </p>
      )}
    </div>
  )
}

/** AI classification and suggested fix for agents (docs/ai-api.md). */
export function AIPanel({ ticket, user }: { ticket: Ticket; user: User }) {
  const query = useQuery({
    queryKey: ticketKeys.ai(ticket.id),
    queryFn: () => getAISuggestion(ticket.id),
    refetchInterval: (q) => (q.state.data?.status === 'pending' ? PENDING_POLL_MS : false),
  })
  const suggestion = query.data

  return (
    <Shell>
      {query.isPending && <Spinner label="Loading the AI suggestion" />}
      {query.isError && <Alert tone="error">Could not load the AI suggestion. {query.error.message}</Alert>}
      {query.isSuccess && suggestion === null && (
        <p className="text-sm text-slate-500">AI triage has not run for this ticket.</p>
      )}
      {suggestion?.status === 'pending' && <Spinner label="AI is analysing this ticket" />}
      {suggestion?.status === 'failed' && (
        <p className="text-sm text-slate-700">
          <strong className="font-semibold">AI suggestion unavailable.</strong>{' '}
          {suggestion.status_reason && AI_REASON_LABELS[suggestion.status_reason]} Triage this ticket by hand.
        </p>
      )}
      {(suggestion?.status === 'ready' || suggestion?.status === 'needs_review') && (
        <Suggestion suggestion={suggestion} ticket={ticket} user={user} />
      )}
    </Shell>
  )
}
