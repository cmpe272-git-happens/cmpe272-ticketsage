import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'

import { getStats, ticketKeys } from '../api/tickets'
import type { TicketPriority, TicketStatus } from '../api/types'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { Spinner } from '../components/ui/Spinner'
import { PRIORITY_LABELS, STATUS_LABELS } from '../lib/labels'

/**
 * Chart colors. Each chart is a single series, so one hue: blue #2a78d6 (passes the
 * palette validator on the white card surface). The meter track is a lighter step of the
 * same ramp; the warning icon uses the reserved "critical" status color with a text label.
 */
const BAR = '#2a78d6'
const TRACK = '#cde2fb'
const CRITICAL = '#d03b3b'

const STATUS_ORDER: TicketStatus[] = ['new', 'assigned', 'in_progress', 'escalated', 'resolved', 'closed']
const PRIORITY_ORDER: TicketPriority[] = ['critical', 'high', 'medium', 'low']

const numberFormat = new Intl.NumberFormat('en-US', { notation: 'compact' })

function StatTile({ label, value, children }: { label: string; value: string; children?: ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-3xl font-semibold tracking-tight text-slate-900">{value}</p>
      {children}
    </div>
  )
}

/** One row per category: name, bar, figure. Bars share one baseline; the longest fills the row. */
function BarList<K extends string>({
  title,
  order,
  labels,
  counts,
}: {
  title: string
  order: K[]
  labels: Record<K, string>
  counts: Partial<Record<K, number>>
}) {
  const total = order.reduce((sum, key) => sum + (counts[key] ?? 0), 0)
  const max = Math.max(1, ...order.map((key) => counts[key] ?? 0))
  const headingId = `chart-${title.toLowerCase().replace(/\W+/g, '-')}`

  return (
    <section aria-labelledby={headingId} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 id={headingId} className="text-sm font-semibold text-slate-900">
        {title}
      </h2>
      <ul className="mt-4 space-y-3">
        {order.map((key) => {
          const count = counts[key] ?? 0
          const share = total ? Math.round((count / total) * 100) : 0
          const description = `${labels[key]}: ${count} ${count === 1 ? 'ticket' : 'tickets'} (${share}%)`
          return (
            <li
              key={key}
              title={description}
              className="grid grid-cols-[6.5rem_1fr_2rem] items-center gap-3 rounded px-1 py-0.5 text-sm hover:bg-slate-50"
            >
              <span className="truncate text-slate-600">{labels[key]}</span>
              <span aria-hidden="true" className="relative h-3">
                {count > 0 && (
                  <span
                    className="absolute inset-y-0 left-0 rounded-r"
                    style={{ width: `${(count / max) * 100}%`, backgroundColor: BAR }}
                  />
                )}
              </span>
              <span className="text-right font-medium tabular-nums text-slate-900">
                <span className="sr-only">{description}</span>
                <span aria-hidden="true">{count}</span>
              </span>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

/** Admin overview from GET /tickets/stats. */
export function DashboardPage() {
  const query = useQuery({ queryKey: ticketKeys.stats, queryFn: getStats })
  const stats = query.data

  const count = (statuses: TicketStatus[]) =>
    statuses.reduce((sum, status) => sum + (stats?.by_status[status] ?? 0), 0)
  const acceptance = Math.round((stats?.ai_acceptance_rate ?? 0) * 100)
  const deflection = Math.round((stats?.deflection_rate ?? 0) * 100)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Dashboard</h1>
        <p className="mt-1 text-sm text-slate-500">Ticket volume, SLA health and how often agents accept the AI.</p>
      </div>

      {query.isPending && <Spinner label="Loading statistics" />}

      {query.isError && (
        <Alert
          tone="error"
          action={
            <Button variant="secondary" onClick={() => query.refetch()}>
              Try again
            </Button>
          }
        >
          Could not load statistics. {query.error.message}
        </Alert>
      )}

      {stats && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
            <StatTile
              label="Open tickets"
              value={numberFormat.format(count(['new', 'assigned', 'in_progress', 'escalated']))}
            />
            <StatTile label="SLA breaches" value={numberFormat.format(stats.sla_breaches)}>
              {stats.sla_breaches > 0 && (
                <p className="mt-2 flex items-center gap-1.5 text-xs font-medium text-slate-700">
                  <svg aria-hidden="true" viewBox="0 0 16 16" className="size-3.5" fill={CRITICAL}>
                    <path d="M8 1.5 15 14H1L8 1.5Zm-.75 4.5v4h1.5V6h-1.5Zm0 5.25v1.5h1.5v-1.5h-1.5Z" />
                  </svg>
                  Needs attention
                </p>
              )}
            </StatTile>
            <StatTile label="AI acceptance rate" value={`${acceptance}%`}>
              {/* Native <meter> for assistive tech; the styled bar below is decorative. */}
              <meter className="sr-only" aria-label="AI acceptance rate" min={0} max={100} value={acceptance} />
              <div
                aria-hidden="true"
                className="mt-3 h-2 overflow-hidden rounded-full"
                style={{ backgroundColor: TRACK }}
              >
                <div className="h-full rounded-full" style={{ width: `${acceptance}%`, backgroundColor: BAR }} />
              </div>
              <p className="mt-2 text-xs text-slate-500">
                {stats.ai_decisions
                  ? `of ${numberFormat.format(stats.ai_decisions)} AI ${stats.ai_decisions === 1 ? 'suggestion' : 'suggestions'} decided`
                  : 'No AI suggestions decided yet'}
              </p>
            </StatTile>
            <StatTile label="Self-service deflection" value={`${deflection}%`}>
              <meter className="sr-only" aria-label="Self-service deflection" min={0} max={100} value={deflection} />
              <div
                aria-hidden="true"
                className="mt-3 h-2 overflow-hidden rounded-full"
                style={{ backgroundColor: TRACK }}
              >
                <div className="h-full rounded-full" style={{ width: `${deflection}%`, backgroundColor: BAR }} />
              </div>
              <p className="mt-2 text-xs text-slate-500">
                {stats.self_service_shown
                  ? `${numberFormat.format(stats.self_service_solved)} of ${numberFormat.format(stats.self_service_shown)} answers solved it, no ticket needed`
                  : 'No self-service answers shown yet'}
              </p>
            </StatTile>
            <StatTile label="Resolved or closed" value={numberFormat.format(count(['resolved', 'closed']))} />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <BarList title="Tickets by status" order={STATUS_ORDER} labels={STATUS_LABELS} counts={stats.by_status} />
            <BarList
              title="Tickets by priority"
              order={PRIORITY_ORDER}
              labels={PRIORITY_LABELS}
              counts={stats.by_priority}
            />
          </div>
        </>
      )}
    </div>
  )
}
