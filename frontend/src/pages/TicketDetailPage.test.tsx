import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { API_BASE_URL } from '../config'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

function detail(label: string) {
  const details = screen.getByRole('region', { name: 'Details' })
  return within(details).getByText(label).parentElement!
}

describe('TicketDetailPage', () => {
  it('lets an agent take a new ticket and move it through the lifecycle', async () => {
    const { user } = renderApp({ route: '/tickets/4', signedInAs: 'agent' })

    expect(await screen.findByRole('heading', { name: "Laptop won't boot after the Windows update" })).toBeInTheDocument()
    expect(detail('Assignee')).toHaveTextContent('Unassigned')

    await user.click(screen.getByRole('button', { name: 'Assign to me' }))
    // Wait for the saved assignee itself: "Start work" is already on the page for a new ticket.
    expect(await within(screen.getByRole('region', { name: 'Details' })).findByText('You')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Start work' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Assign to me' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Start work' }))
    expect(await screen.findByRole('button', { name: 'Resolve' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Escalate' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Resolve' }))
    expect(await screen.findByRole('button', { name: 'Close' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reopen' })).toBeInTheDocument()
    expect(detail('Resolved')).toBeInTheDocument()
  })

  it("shows people's names instead of ids (#187)", async () => {
    renderApp({ route: '/tickets/2', signedInAs: 'agent' })

    expect(await screen.findByText('Requester')).toBeInTheDocument()
    expect(detail('Requester')).toHaveTextContent('Demo Employee 1')
    expect(detail('Assignee')).toHaveTextContent('Demo Agent 2')
    expect(screen.queryByText(/#\d+$/)).not.toBeInTheDocument()
  })

  it('names the support agent in comments for the requester (#187)', async () => {
    renderApp({ route: '/tickets/1', signedInAs: 'employee' })

    expect((await screen.findAllByText('Demo Agent 1 (support team)')).length).toBeGreaterThan(0)
    expect(screen.queryByText(/Agent #/)).not.toBeInTheDocument()
  })

  it('shows the server message when a transition is rejected', async () => {
    server.use(
      http.patch(`${API_BASE_URL}/tickets/:id`, () =>
        HttpResponse.json({ detail: 'Cannot transition from new to in_progress' }, { status: 409 }),
      ),
    )
    const { user } = renderApp({ route: '/tickets/4', signedInAs: 'agent' })

    await user.click(await screen.findByRole('button', { name: 'Start work' }))

    expect(await screen.findByText('Cannot transition from new to in_progress')).toBeInTheDocument()
  })

  it('saves manual triage', async () => {
    const { user } = renderApp({ route: '/tickets/5', signedInAs: 'agent' })
    const triage = await screen.findByRole('form', { name: 'Triage' })

    await user.selectOptions(within(triage).getByLabelText('Category'), 'software')
    await user.selectOptions(within(triage).getByLabelText('Priority'), 'low')
    await user.selectOptions(within(triage).getByLabelText('Support group'), 'Service Desk')
    await user.click(within(triage).getByRole('button', { name: 'Save triage' }))

    // Scoped to Details: the AI panel on this ticket also suggests "Software & apps".
    const details = within(screen.getByRole('region', { name: 'Details' }))
    expect(await details.findByText('Software & apps')).toBeInTheDocument()
    expect(detail('Support group')).toHaveTextContent('Service Desk')
  })

  it('shows employees their ticket without agent tools or internal notes', async () => {
    renderApp({ route: '/tickets/1', signedInAs: 'employee' })

    expect(await screen.findByRole('heading', { name: 'VPN not connecting after password change' })).toBeInTheDocument()
    expect(await screen.findByText(/Please sign out of GlobalProtect/)).toBeInTheDocument()
    expect(screen.getByText('It started right after I changed my password at 9am.')).toBeInTheDocument()
    expect(screen.queryByText(/Cached credentials in GlobalProtect/)).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Actions' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'AI triage' })).not.toBeInTheDocument()
    expect(screen.queryByLabelText(/Internal note/)).not.toBeInTheDocument()
  })

  it('lets an agent add an internal note', async () => {
    const { user } = renderApp({ route: '/tickets/1', signedInAs: 'agent' })

    await user.type(await screen.findByLabelText('Add a comment'), 'Gateway logs look clean.')
    await user.click(screen.getByLabelText('Internal note (hidden from the requester)'))
    await user.click(screen.getByRole('button', { name: 'Add internal note' }))

    // selector: React mirrors a controlled textarea's value into its text, so skip the textarea.
    const note = (await screen.findByText('Gateway logs look clean.', { selector: 'p' })).closest('li')!
    expect(note).toHaveTextContent('You')
    expect(note).toHaveTextContent('Internal note')
    expect(screen.getByLabelText('Add a comment')).toHaveValue('')
  })

  it("does not show employees someone else's ticket", async () => {
    renderApp({ route: '/tickets/4', signedInAs: 'employee' })

    expect(await screen.findByRole('heading', { name: 'Ticket not found' })).toBeInTheDocument()
  })
})
