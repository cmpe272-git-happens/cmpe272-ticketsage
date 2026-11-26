import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { API_BASE_URL } from '../config'
import { MOCK_USERS } from '../mocks/accounts'
import { db } from '../mocks/db'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

/** Data rows of the audit table, as text. */
async function rows() {
  return within(await screen.findByRole('table'))
    .getAllByRole('row')
    .slice(1)
    .map((row) => row.textContent)
}

describe('AuditLogPage', () => {
  it('lists every change newest first, with who did it and readable details', async () => {
    renderApp({ route: '/audit', signedInAs: 'admin' })

    expect(await screen.findByRole('heading', { name: 'Audit log' })).toBeInTheDocument()
    expect(await screen.findByText('Showing 1–18 of 18 entries')).toBeInTheDocument()
    const [newest, second] = await rows()
    expect(newest).toContain('TicketSage AI')
    expect(newest).toContain('AI suggested a triage')
    expect(newest).toContain('INC-1004')
    expect(await screen.findByText(/Laptop & devices · Critical · Service Desk · 88% confident · cites KB-0043/)).toBeInTheDocument()
    expect(second).toContain('Demo Employee 2')
    expect(second).toContain('Created the ticket')
    // An override shows what the AI said next to what the agent applied.
    expect(
      screen.getByText('AI said Account & access · Medium · Identity & Access; applied Email & calendar · Low · Service Desk'),
    ).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: 'INC-1004' })[0]).toHaveAttribute('href', '/tickets/4')
  })

  it('filters by ticket number, by person, and by AI or people', async () => {
    const { user } = renderApp({ route: '/audit', signedInAs: 'admin' })
    await screen.findByText('Showing 1–18 of 18 entries')

    await user.type(screen.getByLabelText('Ticket number'), 'inc-1001')
    await user.click(screen.getByRole('button', { name: 'Filter' }))
    expect(await screen.findByText('Showing 1–6 of 6 entries')).toBeInTheDocument()

    await user.selectOptions(screen.getByLabelText('Done by'), 'AI and system')
    expect(await screen.findByText('Showing 1–1 of 1 entry')).toBeInTheDocument()
    expect((await rows())[0]).toContain('AI suggested a triage')
    // The ticket filter is kept when another filter changes.
    expect(screen.getByLabelText('Ticket number')).toHaveValue('inc-1001')

    await user.click(screen.getByRole('button', { name: 'Clear filters' }))
    expect(await screen.findByText('Showing 1–18 of 18 entries')).toBeInTheDocument()
    expect(screen.getByLabelText('Ticket number')).toHaveValue('')

    await user.selectOptions(await screen.findByLabelText('Person'), 'Demo Agent 1 (Support agent)')
    expect(await screen.findByText('Showing 1–4 of 4 entries')).toBeInTheDocument()
    for (const row of await rows()) expect(row).toContain('Demo Agent 1')
  })

  it("records new activity and opens a ticket's trail from the ticket page", async () => {
    const { user } = renderApp({ route: '/tickets/4', signedInAs: 'admin' })

    const ai = await screen.findByRole('region', { name: 'AI triage' })
    await user.click(await within(ai).findByRole('button', { name: 'Accept suggestion' }))
    await within(ai).findByText(/Accepted/)
    await user.click(screen.getByRole('link', { name: 'View audit trail' }))

    expect(await screen.findByRole('heading', { name: 'Audit log' })).toBeInTheDocument()
    expect(screen.getByLabelText('Ticket number')).toHaveValue('INC-1004')
    expect(await screen.findByText('Showing 1–3 of 3 entries')).toBeInTheDocument()
    const [accepted] = await rows()
    expect(accepted).toContain('Demo Admin 1')
    expect(accepted).toContain('Accepted the AI suggestion')
    expect(accepted).toContain('Applied Laptop & devices · Critical · Service Desk')
  })

  it('pages through long results', async () => {
    const agent = MOCK_USERS.find((u) => u.role === 'agent')!
    for (let i = 0; i < 10; i++) db.addComment(6, `Update ${i}`, true, agent)
    const { user } = renderApp({ route: '/audit', signedInAs: 'admin' })

    expect(await screen.findByText('Showing 1–25 of 28 entries')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Next' }))
    expect(await screen.findByText('Showing 26–28 of 28 entries')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
  })

  it('explains an empty result and a failed load', async () => {
    const { user } = renderApp({ route: '/audit?ticket=INC-9999', signedInAs: 'admin' })
    expect(await screen.findByText('No audit entries match these filters.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'clear the filters' }))
    expect(await screen.findByText('Showing 1–18 of 18 entries')).toBeInTheDocument()

    server.use(http.get(`${API_BASE_URL}/audit`, () => HttpResponse.json({ detail: 'Database is down' }, { status: 500 })))
    await user.selectOptions(screen.getByLabelText('Done by'), 'People')
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load the audit log. Database is down')
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })
})
