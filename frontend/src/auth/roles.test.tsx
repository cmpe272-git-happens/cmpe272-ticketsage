import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { MOCK_PASSWORD } from '../mocks/accounts'
import { renderApp } from '../test/renderApp'

function navLinks() {
  return within(screen.getByRole('navigation', { name: 'Main' }))
    .getAllByRole('link')
    .map((link) => link.textContent)
}

describe('role-based navigation', () => {
  it('sends an agent to the queue after sign-in, with the agent menu', async () => {
    const { user } = renderApp({ route: '/login' })

    await user.type(screen.getByLabelText('Work email'), 'agent1@ticketsage.local')
    await user.type(screen.getByLabelText('Password'), MOCK_PASSWORD)
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Queue' })).toBeInTheDocument()
    expect(navLinks()).toEqual(['Queue', 'My tickets', 'New ticket'])
  })

  it('starts an admin on the dashboard, with the full menu', async () => {
    renderApp({ route: '/', signedInAs: 'admin' })

    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
    expect(navLinks()).toEqual(['Dashboard', 'Approvals', 'Queue', 'Audit log', 'My tickets', 'New ticket'])
  })

  it('keeps employees out of the agent queue', async () => {
    renderApp({ route: '/queue', signedInAs: 'employee' })

    expect(await screen.findByRole('heading', { name: "You don't have access to this page" })).toBeInTheDocument()
    expect(screen.getByText('This page is only for support agents and admins.')).toBeInTheDocument()
    expect(navLinks()).toEqual(['My tickets', 'New ticket'])
  })

  it.each(['/dashboard', '/audit', '/approvals'])('keeps agents out of the admin page %s', async (route) => {
    renderApp({ route, signedInAs: 'agent' })

    expect(await screen.findByRole('heading', { name: "You don't have access to this page" })).toBeInTheDocument()
  })
})
