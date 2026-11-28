import { screen, waitFor, within } from '@testing-library/react'
import { http } from 'msw'
import { describe, expect, it } from 'vitest'

import { API_BASE_URL } from '../../config'
import { MOCK_USERS } from '../../mocks/accounts'
import { db } from '../../mocks/db'
import { renderApp } from '../../test/renderApp'
import { server } from '../../test/server'

const employee2 = MOCK_USERS.find((u) => u.id === 2)!
const admin = MOCK_USERS.find((u) => u.role === 'admin')!

/** Counts requests to a path without answering them, so the mock API still does. */
function countRequests(method: 'get' | 'post', path: string) {
  const counter = { calls: 0 }
  server.use(
    http[method](`${API_BASE_URL}${path}`, () => {
      counter.calls += 1
    }),
  )
  return counter
}

describe('duplicate warning on the New ticket form', () => {
  it("warns an employee about their own open ticket that looks the same", async () => {
    const { user } = renderApp({ route: '/tickets/new', signedInAs: 'employee' })

    await user.type(await screen.findByLabelText('Title'), 'VPN not connecting since my password change')

    const warning = await screen.findByRole('region', { name: 'You may have reported this already' })
    const link = within(warning).getByRole('link', { name: /INC-1001/ })
    expect(link).toHaveAttribute('href', '/tickets/1')
    expect(link).toHaveAttribute('target', '_blank')
    expect(warning).toHaveTextContent('VPN not connecting after password change · In progress')
  })

  it('shows agents similar tickets from anyone', async () => {
    const { user } = renderApp({ route: '/tickets/new', signedInAs: 'agent' })

    await user.type(await screen.findByLabelText('Title'), "Laptop won't boot after a Windows update")

    const warning = await screen.findByRole('region', { name: 'This may already be reported' })
    expect(within(warning).getByRole('link', { name: /INC-1004/ })).toBeInTheDocument()
  })

  it("never shows an employee someone else's ticket", async () => {
    const asked = countRequests('post', '/tickets/similar')
    const { user } = renderApp({ route: '/tickets/new', signedInAs: 'employee' })

    // INC-1004 is the same problem, but it belongs to another employee.
    await user.type(await screen.findByLabelText('Title'), "Laptop won't boot after a Windows update")

    await waitFor(() => expect(asked.calls).toBe(1))
    await new Promise((resolve) => setTimeout(resolve, 100))
    expect(screen.queryByRole('region', { name: /reported/ })).not.toBeInTheDocument()
  })
})

describe('possible duplicates on the ticket page', () => {
  it('lists open tickets that look like the same problem for agents', async () => {
    const ticket = db.createTicket(
      {
        type: 'incident',
        title: 'Laptop does not boot after the Windows update',
        description: 'It stops at the spinning circle since last night.',
        category: null,
        priority: null,
      },
      employee2,
    )
    renderApp({ route: `/tickets/${ticket.id}`, signedInAs: 'agent' })

    const panel = await screen.findByRole('region', { name: 'Possible duplicates' })
    expect(within(panel).getByRole('link', { name: 'INC-1004' })).toHaveAttribute('href', '/tickets/4')
    expect(panel).toHaveTextContent('Nothing is merged automatically.')
  })

  it('stays hidden when nothing looks the same', async () => {
    const asked = countRequests('get', '/tickets/1/similar')
    renderApp({ route: '/tickets/1', signedInAs: 'agent' })

    await waitFor(() => expect(asked.calls).toBe(1))
    await screen.findByRole('region', { name: 'AI triage' })
    await new Promise((resolve) => setTimeout(resolve, 100))
    expect(screen.queryByRole('region', { name: 'Possible duplicates' })).not.toBeInTheDocument()
  })
})

describe('thumbs up and down on an AI suggestion', () => {
  it('records one vote per agent, lets them change it, and keeps a note', async () => {
    const { user } = renderApp({ route: '/tickets/4', signedInAs: 'agent' })

    const rating = await screen.findByRole('group', { name: 'Rate this suggestion' })
    const helpful = within(rating).getByRole('button', { name: /^Helpful/ })
    const notHelpful = within(rating).getByRole('button', { name: /^Not helpful/ })
    expect(helpful).toHaveAttribute('aria-pressed', 'false')

    await user.click(helpful)
    await waitFor(() => expect(helpful).toHaveAttribute('aria-pressed', 'true'))
    expect(helpful).toHaveTextContent('Helpful 1')

    // Voting again changes the vote rather than adding one.
    await user.click(notHelpful)
    await waitFor(() => expect(notHelpful).toHaveAttribute('aria-pressed', 'true'))
    expect(helpful).toHaveTextContent('Helpful 0')
    expect(notHelpful).toHaveTextContent('Not helpful 1')

    await user.type(screen.getByLabelText('What was wrong? (optional)'), 'The fix is for Macs; this is a Windows laptop.')
    await user.click(screen.getByRole('button', { name: 'Send' }))
    expect(await screen.findByText('Thanks. Your note was saved with the rating.')).toBeInTheDocument()

    const entries = db.auditLog({ ticket_number: 'INC-1004', limit: 50 }, admin).items
    const notes = entries.filter((e) => e.action === 'ai_suggestion.feedback').map((e) => e.details.comment)
    expect(notes).toContain('The fix is for Macs; this is a Windows laptop.')
  })
})
