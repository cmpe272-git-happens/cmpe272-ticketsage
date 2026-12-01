import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { MOCK_PASSWORD } from '../mocks/accounts'
import { renderApp } from '../test/renderApp'

describe('LoginPage', () => {
  it('sends signed-out visitors to the login page', async () => {
    renderApp({ route: '/tickets' })

    expect(await screen.findByRole('heading', { name: 'Sign in to TicketSage' })).toBeInTheDocument()
  })

  it('signs in and lands on My tickets', async () => {
    const { user } = renderApp({ route: '/login' })

    await user.type(screen.getByLabelText('Work email'), 'employee1@ticketsage.local')
    await user.type(screen.getByLabelText('Password'), MOCK_PASSWORD)
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'My tickets' })).toBeInTheDocument()
    expect(screen.getByText('Demo Employee 1')).toBeInTheDocument()
  })

  it('returns to the page the visitor asked for after signing in', async () => {
    const { user } = renderApp({ route: '/tickets/new' })

    await user.type(await screen.findByLabelText('Work email'), 'employee1@ticketsage.local')
    await user.type(screen.getByLabelText('Password'), MOCK_PASSWORD)
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'New ticket' })).toBeInTheDocument()
  })

  it('shows the server error for a wrong password', async () => {
    const { user } = renderApp({ route: '/login' })

    await user.type(screen.getByLabelText('Work email'), 'employee1@ticketsage.local')
    await user.type(screen.getByLabelText('Password'), 'wrong-password')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password')
    expect(screen.queryByRole('heading', { name: 'My tickets' })).not.toBeInTheDocument()
  })

  it('validates the form before calling the API', async () => {
    const { user } = renderApp({ route: '/login' })

    await user.type(screen.getByLabelText('Work email'), 'not-an-email')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(screen.getByLabelText('Work email')).toHaveAccessibleDescription('Enter a valid email address.')
    expect(screen.getByLabelText('Password')).toHaveAccessibleDescription('Enter your password.')
  })

  it('shows and hides the password without submitting the form', async () => {
    const { user } = renderApp({ route: '/login' })

    const password = screen.getByLabelText('Password')
    await user.type(password, MOCK_PASSWORD)
    expect(password).toHaveAttribute('type', 'password')

    await user.click(screen.getByRole('button', { name: 'Show password' }))
    expect(password).toHaveAttribute('type', 'text')
    expect(password).toHaveValue(MOCK_PASSWORD)
    expect(screen.getByRole('button', { name: 'Hide password' })).toHaveAttribute('aria-pressed', 'true')

    await user.click(screen.getByRole('button', { name: 'Hide password' }))
    expect(password).toHaveAttribute('type', 'password')
    expect(screen.getByRole('button', { name: 'Show password' })).toHaveAttribute('aria-pressed', 'false')

    // The toggle never submits: the empty email would otherwise show a validation error.
    expect(screen.getByLabelText('Work email')).not.toHaveAccessibleDescription()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('keeps validation errors under the password field with the toggle in place', async () => {
    const { user } = renderApp({ route: '/login' })

    await user.click(screen.getByRole('button', { name: 'Show password' }))
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    const password = screen.getByLabelText('Password')
    expect(password).toHaveAttribute('type', 'text')
    expect(password).toHaveAccessibleDescription('Enter your password.')
  })

  it('signs out, and the next user starts on their own home page rather than the last page', async () => {
    const { user } = renderApp({ route: '/tickets/new', signedInAs: 'employee' })

    await user.click(await screen.findByRole('button', { name: 'Sign out' }))
    expect(await screen.findByRole('heading', { name: 'Sign in to TicketSage' })).toBeInTheDocument()

    await user.type(screen.getByLabelText('Work email'), 'agent1@ticketsage.local')
    await user.type(screen.getByLabelText('Password'), MOCK_PASSWORD)
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    expect(await screen.findByRole('heading', { name: 'Queue' })).toBeInTheDocument()
    expect(screen.getByText('Demo Agent 1')).toBeInTheDocument()
  })
})
