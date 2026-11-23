import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderApp } from '../test/renderApp'

describe('NewTicketPage', () => {
  it('asks for a title and description before submitting', async () => {
    const { user } = renderApp({ route: '/tickets/new', signedInAs: 'employee' })

    await user.click(await screen.findByRole('button', { name: 'Submit ticket' }))

    expect(screen.getByLabelText('Title')).toHaveAccessibleDescription('Give your ticket a short title.')
    expect(screen.getByLabelText('Description')).toBeInvalid()
    expect(screen.getByRole('heading', { name: 'New ticket' })).toBeInTheDocument()

    // The error goes away as soon as the field is edited.
    await user.type(screen.getByLabelText('Title'), 'Printer jams')
    expect(screen.getByLabelText('Title')).toBeValid()
    expect(screen.queryByText('Give your ticket a short title.')).not.toBeInTheDocument()
  })

  it('submits a service request and shows it at the top of My tickets', async () => {
    const { user } = renderApp({ route: '/tickets/new', signedInAs: 'employee' })

    await user.click(await screen.findByRole('radio', { name: /I need something/ }))
    await user.type(screen.getByLabelText('Title'), 'Need a second monitor')
    await user.type(
      screen.getByLabelText('Description'),
      'My team moved to the new office and my desk has no external monitor.',
    )
    await user.selectOptions(screen.getByLabelText('Category (optional)'), 'hardware')
    await user.click(screen.getByRole('button', { name: 'Submit ticket' }))

    expect(await screen.findByText(/was submitted/)).toHaveTextContent('Ticket REQ-1008 was submitted.')

    const rows = within(await screen.findByRole('table')).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(4)
    expect(rows[0]).toHaveTextContent('REQ-1008')
    expect(rows[0]).toHaveTextContent('Need a second monitor')
    expect(rows[0]).toHaveTextContent('Laptop & devices')
    expect(rows[0]).toHaveTextContent('Pending triage')
    expect(rows[0]).toHaveTextContent('New')
  })
})
