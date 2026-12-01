import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderApp } from '../test/renderApp'

async function queueRows() {
  return within(await screen.findByRole('table')).getAllByRole('row').slice(1)
}

describe('QueuePage', () => {
  it('lists every open ticket with the most urgent SLA first', async () => {
    renderApp({ route: '/queue', signedInAs: 'agent' })

    const rows = await queueRows()
    expect(rows.map((row) => row.querySelector('td')!.textContent)).toEqual([
      'INC-1006Incident', // breached
      'REQ-1002Service request', // due soon
      'INC-1001Incident',
      'INC-1007Incident',
      'REQ-1005Service request', // no SLA yet: oldest first
      'INC-1004Incident',
    ])
    expect(rows[0]).toHaveTextContent('SLA breached')
    expect(rows[1]).toHaveTextContent('Due soon')
    expect(rows[2]).toHaveTextContent('You') // INC-1001 is assigned to agent1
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

  it('shows an empty state when nothing matches', async () => {
    const { user } = renderApp({ route: '/queue?view=mine', signedInAs: 'admin' })

    expect(await screen.findByRole('heading', { name: 'Nothing in this queue' })).toBeInTheDocument()
    await user.selectOptions(screen.getByLabelText('Show'), 'all')
    expect(await queueRows()).toHaveLength(6)
  })
})
