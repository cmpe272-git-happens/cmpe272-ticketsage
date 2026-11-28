import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { API_BASE_URL } from '../config'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

function tile(label: string) {
  return screen.getByText(label).parentElement!
}

describe('DashboardPage', () => {
  it('shows ticket counts, SLA breaches and the AI acceptance rate', async () => {
    renderApp({ route: '/dashboard', signedInAs: 'admin' })

    expect(await screen.findByText('Open tickets')).toBeInTheDocument()
    expect(tile('Open tickets')).toHaveTextContent('6')
    expect(tile('Resolved or closed')).toHaveTextContent('1')
    expect(tile('SLA breaches')).toHaveTextContent('1Needs attention')
    expect(tile('AI acceptance rate')).toHaveTextContent('50%')
    expect(screen.getByRole('meter', { name: 'AI acceptance rate' })).toHaveValue(50)
    expect(tile('AI acceptance rate')).toHaveTextContent(/of \d+ AI suggestions decided/)
    expect(tile('Self-service deflection')).toHaveTextContent('0%No self-service answers shown yet')

    const byStatus = within(screen.getByRole('region', { name: 'Tickets by status' }))
    expect(byStatus.getByText('In progress: 2 tickets (29%)')).toBeInTheDocument()
    expect(byStatus.getByText('Escalated: 1 ticket (14%)')).toBeInTheDocument()

    const byPriority = within(screen.getByRole('region', { name: 'Tickets by priority' }))
    expect(byPriority.getByText('High: 2 tickets (40%)')).toBeInTheDocument()
  })

  it('shows the real acceptance rate and the self-service deflection (#185, #186)', async () => {
    server.use(
      http.get(`${API_BASE_URL}/tickets/stats`, () =>
        HttpResponse.json({
          by_status: { new: 3 },
          by_priority: {},
          sla_breaches: 0,
          ai_acceptance_rate: 0.75,
          ai_decisions: 4,
          self_service_shown: 22,
          self_service_solved: 4,
          deflection_rate: 4 / 22,
        }),
      ),
    )
    renderApp({ route: '/dashboard', signedInAs: 'admin' })

    expect(await screen.findByText('Self-service deflection')).toBeInTheDocument()
    expect(tile('AI acceptance rate')).toHaveTextContent('75%of 4 AI suggestions decided')
    expect(tile('Self-service deflection')).toHaveTextContent('18%4 of 22 answers solved it, no ticket needed')
    expect(screen.getByRole('meter', { name: 'Self-service deflection' })).toHaveValue(18)
  })

  it('shows an error with a retry button when stats fail to load', async () => {
    server.use(http.get(`${API_BASE_URL}/tickets/stats`, () => HttpResponse.json({ detail: 'Boom' }, { status: 500 })))
    renderApp({ route: '/dashboard', signedInAs: 'admin' })

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load statistics. Boom')
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })
})
