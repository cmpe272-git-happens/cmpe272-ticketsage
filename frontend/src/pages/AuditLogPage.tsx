import { keepPreviousData, useQuery } from '@tanstack/react-query'
import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'

import { auditKeys, listAudit, listAuditActors } from '../api/audit'
import type { AuditActorType, AuditEntry, AuditFilters } from '../api/types'
import { useGroups } from '../api/useGroups'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { SelectField, TextField } from '../components/ui/fields'
import { Spinner } from '../components/ui/Spinner'
import { actionLabel, describeEntry } from '../lib/audit'
import { formatDateTime, ROLE_LABELS } from '../lib/labels'

export const AUDIT_PAGE_SIZE = 25

/** Filters live in the URL (?ticket=&person=&by=&page=), so a ticket can link to its trail. */
function readFilters(params: URLSearchParams) {
  const person = Number(params.get('person'))
  const page = Number(params.get('page'))
  const by = params.get('by')
  return {
    ticket: params.get('ticket')?.trim() ?? '',
    person: Number.isInteger(person) && person > 0 ? person : undefined,
    by: by === 'human' || by === 'system' ? (by as AuditActorType) : undefined,
    page: Number.isInteger(page) && page > 1 ? page : 1,
  }
}

function Who({ entry }: { entry: AuditEntry }) {
  if (entry.actor_id === null) {
    const ai = entry.action.startsWith('ai_suggestion.')
    return (
      <span className="inline-flex items-center gap-1.5 font-medium text-slate-900">
        <span className="rounded bg-indigo-600 px-1.5 py-0.5 text-[10px] font-bold text-white">{ai ? 'AI' : 'SYS'}</span>
        {ai ? 'TicketSage AI' : 'System'}
      </span>
    )
  }
  return (
    <span>
      <span className="font-medium text-slate-900">{entry.actor_name ?? `User #${entry.actor_id}`}</span>
      {entry.actor_role && <span className="block text-xs text-slate-500">{ROLE_LABELS[entry.actor_role]}</span>}
    </span>
  )
}

/** Audit log for admins (#71): every ticket change, AI suggestion and decision, newest first. */
export function AuditLogPage() {
  const [params, setParams] = useSearchParams()
  const current = readFilters(params)
  const filters: AuditFilters = {
    ticket_number: current.ticket || undefined,
    actor_id: current.person,
    actor_type: current.by,
    limit: AUDIT_PAGE_SIZE,
    offset: (current.page - 1) * AUDIT_PAGE_SIZE,
  }
  const query = useQuery({
    queryKey: auditKeys.list(filters),
    queryFn: () => listAudit(filters),
    placeholderData: keepPreviousData,
  })
  const actors = useQuery({ queryKey: auditKeys.actors, queryFn: listAuditActors })
  const { groupName } = useGroups()
  const people = actors.data ?? []
  const personName = (id: number) => people.find((person) => person.id === id)?.name ?? `User #${id}`
  const filtered = Boolean(current.ticket || current.person || current.by)

  function handleFilter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const next = new URLSearchParams()
    for (const key of ['ticket', 'person', 'by']) {
      const value = String(form.get(key) ?? '').trim()
      if (value) next.set(key, value)
    }
    setParams(next)
  }

  function goToPage(page: number) {
    const next = new URLSearchParams(params)
    if (page > 1) next.set('page', String(page))
    else next.delete('page')
    setParams(next)
  }

  const page = query.data
  const first = page && page.total > 0 ? (current.page - 1) * AUDIT_PAGE_SIZE + 1 : 0
  const last = page ? (current.page - 1) * AUDIT_PAGE_SIZE + page.items.length : 0

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Audit log</h1>
        <p className="mt-1 text-sm text-slate-500">
          Every ticket change, AI suggestion and decision: who did it, and when.
        </p>
      </div>

      {/* Keyed on the URL, so the fields reset when a link or "Clear filters" changes it. */}
      <form
        key={`${current.ticket}|${current.person ?? ''}|${current.by ?? ''}`}
        aria-label="Filter the audit log"
        onSubmit={handleFilter}
        className="grid items-end gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-[1fr_1fr_1fr_auto]"
      >
        <TextField label="Ticket number" name="ticket" placeholder="e.g. INC-1025" defaultValue={current.ticket} />
        <SelectField
          label="Person"
          name="person"
          defaultValue={current.person ?? ''}
          onChange={(event) => event.currentTarget.form?.requestSubmit()}
        >
          <option value="">Anyone</option>
          {people.map((person) => (
            <option key={person.id} value={person.id}>
              {person.name} ({ROLE_LABELS[person.role]})
            </option>
          ))}
        </SelectField>
        <SelectField
          label="Done by"
          name="by"
          defaultValue={current.by ?? ''}
          onChange={(event) => event.currentTarget.form?.requestSubmit()}
        >
          <option value="">People, AI and system</option>
          <option value="human">People</option>
          <option value="system">AI and system</option>
        </SelectField>
        <div className="flex gap-2">
          <Button type="submit">Filter</Button>
          {filtered && (
            <Button variant="ghost" onClick={() => setParams(new URLSearchParams())}>
              Clear filters
            </Button>
          )}
        </div>
      </form>

      {query.isPending && <Spinner label="Loading the audit log" />}

      {query.isError && (
        <Alert
          tone="error"
          action={
            <Button variant="secondary" onClick={() => void query.refetch()}>
              Try again
            </Button>
          }
        >
          Could not load the audit log. {query.error.message}
        </Alert>
      )}

      {page && page.total === 0 && (
        <div className="rounded-xl border border-slate-200 bg-white px-6 py-12 text-center shadow-sm">
          <p className="font-medium text-slate-900">
            {filtered ? 'No audit entries match these filters.' : 'Nothing has been recorded yet.'}
          </p>
          {filtered && (
            <p className="mt-1 text-sm text-slate-500">
              Check the ticket number, or{' '}
              <button
                type="button"
                className="font-medium text-indigo-700 hover:underline"
                onClick={() => setParams(new URLSearchParams())}
              >
                clear the filters
              </button>
              .
            </p>
          )}
        </div>
      )}

      {page && page.total > 0 && (
        <div className={`space-y-3 transition-opacity ${query.isPlaceholderData ? 'opacity-60' : ''}`}>
          {/* <output> is a polite live region, so the new count is announced after filtering. */}
          <output className="block text-sm text-slate-500">
            Showing {first}–{last} of {page.total} {page.total === 1 ? 'entry' : 'entries'}
          </output>
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th scope="col" className="px-4 py-3">When</th>
                  <th scope="col" className="px-4 py-3">Who</th>
                  <th scope="col" className="px-4 py-3">What</th>
                  <th scope="col" className="px-4 py-3">Ticket</th>
                  <th scope="col" className="px-4 py-3">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {page.items.map((entry) => (
                  <tr key={entry.id} className="align-top hover:bg-slate-50">
                    <td className="whitespace-nowrap px-4 py-3 text-slate-600">
                      <time dateTime={entry.created_at}>{formatDateTime(entry.created_at)}</time>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <Who entry={entry} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-800">{actionLabel(entry.action)}</td>
                    <td className="whitespace-nowrap px-4 py-3">
                      {entry.entity_type === 'ticket' ? (
                        <Link
                          to={`/tickets/${entry.entity_id}`}
                          className="font-mono font-medium text-indigo-700 hover:underline"
                        >
                          {entry.ticket_number ?? `#${entry.entity_id}`}
                        </Link>
                      ) : (
                        `${entry.entity_type} #${entry.entity_id}`
                      )}
                    </td>
                    <td className="min-w-64 px-4 py-3 text-slate-600">
                      {describeEntry(entry, { groupName, personName })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {page.total > AUDIT_PAGE_SIZE && (
            <nav aria-label="Audit log pages" className="flex items-center justify-end gap-2">
              <Button variant="secondary" disabled={current.page <= 1} onClick={() => goToPage(current.page - 1)}>
                Previous
              </Button>
              <Button variant="secondary" disabled={last >= page.total} onClick={() => goToPage(current.page + 1)}>
                Next
              </Button>
            </nav>
          )}
        </div>
      )}
    </div>
  )
}
