import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { API_BASE_URL } from '../config'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

async function queueRows() {
  return within(await screen.findByRole('table')).getAllByRole('row').slice(1)
}

describe('QueuePage', () => {
  it('shows the triage deadline and the AI suggestion for untriaged tickets (#188)', async () => {
    const soon = new Date(Date.now() + 12 * 60 * 1000).toISOString()
    server.use(
      http.get(`${API_BASE_URL}/tickets/triage-hints`, () =>
        HttpResponse.json([
          {
            ticket_id: 4,
            triage_due_at: soon,
            triage_breached: false,
            ai_category: 'security',
            ai_priority: 'critical',
            ai_support_group_id: 4,
          },
        ]),
      ),
    )
    renderApp({ route: '/queue', signedInAs: 'agent' })

    const row = (await queueRows()).find((r) => r.textContent!.includes('INC-1004'))!
    expect(await within(row).findByText(/AI suggests/)).toHaveTextContent('AI suggests: Critical · Identity & Access')
    expect(row).toHaveTextContent('Pending triage')
    expect(row).toHaveTextContent('Triage due in 11m')
    // Due in 12 minutes: right after the breached ticket, before the ones due in hours.
    const order = (await queueRows()).map((r) => r.querySelector('td')!.textContent)
    expect(order.slice(0, 2)).toEqual(['INC-1006Incident', 'INC-1004Incident'])
  })

  it('still works when the triage hints fail to load', async () => {
    server.use(http.get(`${API_BASE_URL}/tickets/triage-hints`, () => HttpResponse.json({}, { status: 500 })))
    renderApp({ route: '/queue', signedInAs: 'agent' })

    expect(await queueRows()).toHaveLength(6)
    expect(screen.queryByText(/AI suggests/)).not.toBeInTheDocument()
  })

  it('lists every open ticket with the most urgent SLA or triage deadline first', async () => {
    renderApp({ route: '/queue', signedInAs: 'agent' })

    expect(await screen.findAllByText(/Triage (due|overdue)/)).not.toHaveLength(0)
    const rows = await queueRows()
    expect(rows.map((row) => row.querySelector('td')!.textContent)).toEqual([
      'INC-1006Incident', // breached
      'INC-1004Incident', // untriaged: by its triage deadline (#188)
      'REQ-1002Service request', // due soon
      'INC-1001Incident',
      'REQ-1005Service request', // untriaged: by its triage deadline
      'INC-1007Incident',
    ])
    expect(rows[0]).toHaveTextContent('SLA breached')
    expect(rows[2]).toHaveTextContent('Due soon')
    expect(rows[3]).toHaveTextContent('You') // INC-1001 is assigned to agent1
    expect(screen.getByRole('status')).toHaveTextContent('6 open · 1 SLA breached · 1 due soon')
  })

  it('links each ticket to its detail page', async () => {
    renderApp({ route: '/queue', signedInAs: 'agent' })

    expect(await screen.findByRole('link', { name: 'Emails to external customers are bouncing' })).toHaveAttribute(
      'href',
      '/tickets/6',
    )
  })

  it('filters to tickets that are not routed to a group yet', async () => {
    const { user } = renderApp({ route: '/queue', signedInAs: 'agent' })
    await queueRows()

    await user.selectOptions(screen.getByLabelText('Show'), 'unrouted')

    const rows = await queueRows()
    expect(rows).toHaveLength(2)
    expect(rows[0]).toHaveTextContent('Not routed')
  })

  it('filters by priority and updates the summary', async () => {
    const { user } = renderApp({ route: '/queue', signedInAs: 'agent' })
    await queueRows()

    await user.selectOptions(screen.getByLabelText('Priority'), 'high')

    const rows = await queueRows()
    expect(rows).toHaveLength(2)
    expect(rows[0]).toHaveTextContent('INC-1006')
    expect(rows[1]).toHaveTextContent('INC-1001')
    expect(screen.getByRole('status')).toHaveTextContent('2 open')
  })

  it('sorts by priority and reverses when the header is clicked again', async () => {
    const { user } = renderApp({ route: '/queue', signedInAs: 'agent' })
    await queueRows()

    const priorityHeader = screen.getByRole('columnheader', { name: 'Priority' })
    await user.click(within(priorityHeader).getByRole('button', { name: 'Priority' }))
    expect(priorityHeader).toHaveAttribute('aria-sort', 'ascending')
    expect((await queueRows())[0]).toHaveTextContent('High')

    await user.click(within(priorityHeader).getByRole('button', { name: /Priority/ }))
    expect(priorityHeader).toHaveAttribute('aria-sort', 'descending')
    expect((await queueRows())[0]).toHaveTextContent('Pending triage')
  })

  it("shows a support group's queue from the queue endpoint", async () => {
    const { user } = renderApp({ route: '/queue', signedInAs: 'agent' })
    await queueRows()

    await user.selectOptions(screen.getByLabelText('Show'), 'Cloud')

    const rows = await queueRows()
    expect(rows).toHaveLength(1)
    expect(rows[0]).toHaveTextContent("Can't open the AWS console from the office network")
  })

  it('searches by number, title or description, together with the view (#207)', async () => {
    const { user } = renderApp({ route: '/queue', signedInAs: 'agent' })
    await queueRows()
    const search = screen.getByLabelText('Search')

    await user.type(search, 'vpn')
    let rows = await queueRows()
    expect(rows).toHaveLength(1)
    expect(rows[0]).toHaveTextContent('VPN not connecting after password change')
    expect(screen.getByRole('status')).toHaveTextContent('1 open')

    await user.clear(search)
    await user.type(search, '550 REJECTED') // description, any case
    rows = await queueRows()
    expect(rows).toHaveLength(1)
    expect(rows[0]).toHaveTextContent('INC-1006')

    await user.clear(search)
    await user.type(search, 'inc1004') // number without the dash
    rows = await queueRows()
    expect(rows).toHaveLength(1)
    expect(rows[0]).toHaveTextContent('INC-1004')

    await user.selectOptions(screen.getByLabelText('Show'), 'Cloud') // search + view
    expect(await screen.findByRole('heading', { name: 'No tickets match your search' })).toBeInTheDocument()

    await user.clear(search)
    rows = await queueRows()
    expect(rows).toHaveLength(1)
    expect(rows[0]).toHaveTextContent("Can't open the AWS console from the office network")

    await user.selectOptions(screen.getByLabelText('Show'), 'all')
    expect(await queueRows()).toHaveLength(6)
  })

  it('shows an empty state when nothing matches', async () => {
    const { user } = renderApp({ route: '/queue?view=mine', signedInAs: 'admin' })

    expect(await screen.findByRole('heading', { name: 'Nothing in this queue' })).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Show'), 'all')
    expect(await queueRows()).toHaveLength(6)
  })
})
