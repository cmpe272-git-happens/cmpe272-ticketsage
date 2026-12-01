import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { API_BASE_URL } from '../config'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

describe('MyTicketsPage', () => {
  it("lists the employee's tickets, newest first, with status and priority", async () => {
    renderApp({ route: '/tickets', signedInAs: 'employee' })

    const table = await screen.findByRole('table')
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(3)

    expect(rows[0]).toHaveTextContent('INC-1001')
    expect(rows[0]).toHaveTextContent('VPN not connecting after password change')
    expect(rows[0]).toHaveTextContent('High')
    expect(rows[0]).toHaveTextContent('In progress')
    expect(rows[2]).toHaveTextContent('Resolved')
  })

  it('filters by status and type, and clears the filters', async () => {
    const { user } = renderApp({ route: '/tickets', signedInAs: 'employee' })
    await screen.findByRole('table')

    await user.selectOptions(screen.getByLabelText('Status'), 'resolved')
    let rows = within(screen.getByRole('table')).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(1)
    expect(rows[0]).toHaveTextContent('INC-1003')

    await user.selectOptions(screen.getByLabelText('Type'), 'request')
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'No tickets match these filters' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Clear filters' }))
    rows = within(screen.getByRole('table')).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(3)
  })

  it('sorts by priority by severity and reverses on a second click', async () => {
    const { user } = renderApp({ route: '/tickets', signedInAs: 'employee' })
    const table = await screen.findByRole('table')
    const header = within(table).getByRole('columnheader', { name: 'Priority' })
    const firstRow = () => within(screen.getByRole('table')).getAllByRole('row')[1]

    await user.click(within(header).getByRole('button', { name: 'Priority' }))
    expect(header).toHaveAttribute('aria-sort', 'ascending')
    expect(firstRow()).toHaveTextContent('High')

    await user.click(within(header).getByRole('button', { name: /Priority/ }))
    expect(header).toHaveAttribute('aria-sort', 'descending')
    expect(firstRow()).toHaveTextContent('Low')
  })

  it('shows an empty state when the user has no tickets', async () => {
    renderApp({ route: '/tickets', signedInAs: 'agent' })

    expect(await screen.findByRole('heading', { name: 'No tickets yet' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Raise your first ticket' })).toHaveAttribute(
      'href',
      '/tickets/new',
    )
  })

  it('shows an error with a retry button when the API fails', async () => {
    server.use(
      http.get(`${API_BASE_URL}/tickets`, () =>
        HttpResponse.json({ detail: 'Database unavailable' }, { status: 503 }),
      ),
    )
    const { user } = renderApp({ route: '/tickets', signedInAs: 'employee' })

    expect(await screen.findByRole('alert')).toHaveTextContent('Database unavailable')

    server.resetHandlers()
    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('table')).toBeInTheDocument()
  })
})
