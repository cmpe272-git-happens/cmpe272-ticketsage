import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { API_BASE_URL } from '../config'
import { MOCK_USERS } from '../mocks/accounts'
import { db } from '../mocks/db'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

describe('ApprovalsPage', () => {
  it('approves a waiting service request with a note, which the audit log keeps', async () => {
    const { user } = renderApp({ route: '/approvals', signedInAs: 'admin' })

    expect(await screen.findByRole('heading', { name: 'Waiting for approval (1)' })).toBeInTheDocument()
    const request = screen.getByRole('article', { name: 'Adobe Acrobat Pro for contract redlines' })
    expect(request).toHaveTextContent('REQ-1005')
    expect(request).toHaveTextContent('Awaiting approval')
    // Already decided: the Salesforce request.
    expect(within(screen.getByRole('region', { name: 'Decided' })).getByRole('listitem')).toHaveTextContent(
      'REQ-1002 Need access to SalesforceApproved',
    )

    // The note is required.
    await user.click(within(request).getByRole('button', { name: 'Approve' }))
    expect(within(request).getByLabelText('Note for the record')).toHaveAccessibleDescription(
      /Add a note for the record/,
    )

    await user.type(within(request).getByLabelText('Note for the record'), 'Legal needs it for contract redlines.')
    await user.click(within(request).getByRole('button', { name: 'Approve' }))

    expect(await screen.findByRole('heading', { name: 'Waiting for approval (0)' })).toBeInTheDocument()
    expect(screen.getByText('No service requests are waiting for approval.')).toBeInTheDocument()
    const decided = within(screen.getByRole('region', { name: 'Decided' })).getAllByRole('listitem')
    expect(decided.map((item) => item.textContent)).toContain('REQ-1005 Adobe Acrobat Pro for contract redlinesApproved')

    // The decision and its note are in the audit log.
    await user.click(screen.getByRole('link', { name: 'Audit log' }))
    await user.type(await screen.findByLabelText('Ticket number'), 'REQ-1005')
    await user.click(screen.getByRole('button', { name: 'Filter' }))
    const row = (await screen.findByText('Approved the request')).closest('tr')!
    expect(row).toHaveTextContent('Demo Admin 1')
    expect(row).toHaveTextContent('Note: "Legal needs it for contract redlines."')
  })

  it('rejects a request and lists new ones as employees submit them', async () => {
    const employee = MOCK_USERS.find((u) => u.role === 'employee')!
    db.createTicket(
      { type: 'request', title: 'Second monitor', description: 'For the new desk.', category: null, priority: null },
      employee,
    )
    const { user } = renderApp({ route: '/approvals', signedInAs: 'admin' })

    expect(await screen.findByRole('heading', { name: 'Waiting for approval (2)' })).toBeInTheDocument()
    // Oldest first: the Acrobat request has waited longest.
    const [oldest, newest] = screen.getAllByRole('article')
    expect(oldest).toHaveTextContent('Adobe Acrobat Pro')
    expect(newest).toHaveTextContent('Second monitor')

    await user.type(within(newest).getByLabelText('Note for the record'), 'Monitors come from the facilities budget.')
    await user.click(within(newest).getByRole('button', { name: 'Reject' }))

    expect(await screen.findByRole('heading', { name: 'Waiting for approval (1)' })).toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Decided' })).getByText('Second monitor').closest('li')).toHaveTextContent(
      'Rejected',
    )
  })

  it('explains a failed load', async () => {
    server.use(http.get(`${API_BASE_URL}/tickets`, () => HttpResponse.json({ detail: 'Database is down' }, { status: 500 })))
    renderApp({ route: '/approvals', signedInAs: 'admin' })

    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load the service requests. Database is down')
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })
})

describe('Manager approval on the ticket page', () => {
  it('shows the requester where the approval stands, without the decision form', async () => {
    renderApp({ route: '/tickets/2', signedInAs: 'employee' })

    const panel = await screen.findByRole('region', { name: 'Manager approval' })
    expect(panel).toHaveTextContent('Approved')
    expect(panel).toHaveTextContent('An IT manager approved this request.')
    expect(within(panel).queryByRole('button', { name: 'Approve' })).not.toBeInTheDocument()
  })

  it('lets an admin decide from the ticket page', async () => {
    const { user } = renderApp({ route: '/tickets/5', signedInAs: 'admin' })

    const panel = await screen.findByRole('region', { name: 'Manager approval' })
    expect(panel).toHaveTextContent('An IT manager needs to approve this request before it is fulfilled.')
    await user.type(within(panel).getByLabelText('Note for the record'), 'Approved for the legal team.')
    await user.click(within(panel).getByRole('button', { name: 'Approve' }))

    expect(await within(panel).findByText('An IT manager approved this request.')).toBeInTheDocument()
    expect(within(panel).queryByLabelText('Note for the record')).not.toBeInTheDocument()
  })

  it('shows nothing about approval on an incident', async () => {
    renderApp({ route: '/tickets/1', signedInAs: 'agent' })

    await screen.findByRole('heading', { name: 'Details' })
    expect(screen.queryByRole('region', { name: 'Manager approval' })).not.toBeInTheDocument()
  })
})
