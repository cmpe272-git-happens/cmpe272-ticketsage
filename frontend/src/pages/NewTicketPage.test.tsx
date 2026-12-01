import { screen, waitFor, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { API_BASE_URL } from '../config'
import { renderApp } from '../test/renderApp'
import { server } from '../test/server'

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

  describe('self-service answers', () => {
    it('suggests a fix from the knowledge base while the employee types', async () => {
      const { user } = renderApp({ route: '/tickets/new', signedInAs: 'employee' })

      await user.type(await screen.findByLabelText('Title'), 'VPN keeps disconnecting')
      await user.type(screen.getByLabelText('Description'), 'GlobalProtect drops every few minutes when I work from home.')

      const suggestion = await screen.findByRole('region', { name: 'Try this first' })
      expect(suggestion).toHaveTextContent('sign in with your current password')
      expect(within(suggestion).getByRole('list', { name: 'Knowledge base articles' })).toHaveTextContent(
        'KB-0001 VPN not connecting › Fix (75% match)',
      )
    })

    it('skips the ticket when the suggestion fixed the problem, and counts it', async () => {
      const solved: unknown[] = []
      server.use(
        http.post(`${API_BASE_URL}/kb/suggest/solved`, async ({ request }) => {
          solved.push(await request.json())
          return new HttpResponse(null, { status: 204 })
        }),
      )
      const { user } = renderApp({ route: '/tickets/new', signedInAs: 'employee' })

      await user.type(await screen.findByLabelText('Title'), 'Printer will not print')
      await user.type(screen.getByLabelText('Description'), 'My print job never comes out on floor 3.')
      const suggestion = await screen.findByRole('region', { name: 'Try this first' })
      await user.click(within(suggestion).getByRole('button', { name: 'That fixed it' }))

      expect(await screen.findByText('Glad that fixed it. No ticket was needed.')).toBeInTheDocument()
      // No ticket was created: still the employee's three tickets.
      expect(within(await screen.findByRole('table')).getAllByRole('row').slice(1)).toHaveLength(3)
      // Counted for the deflection rate with the article ids only, never the text (#186).
      expect(solved).toEqual([{ doc_ids: ['KB-0009'] }])
    })

    it('still skips the ticket when counting it fails', async () => {
      server.use(
        http.post(`${API_BASE_URL}/kb/suggest/solved`, () => HttpResponse.json({ detail: 'Down' }, { status: 500 })),
      )
      const { user } = renderApp({ route: '/tickets/new', signedInAs: 'employee' })

      await user.type(await screen.findByLabelText('Title'), 'Printer will not print')
      await user.type(screen.getByLabelText('Description'), 'My print job never comes out on floor 3.')
      const suggestion = await screen.findByRole('region', { name: 'Try this first' })
      await user.click(within(suggestion).getByRole('button', { name: 'That fixed it' }))

      expect(await screen.findByText('Glad that fixed it. No ticket was needed.')).toBeInTheDocument()
    })

    it.each([
      ['there is no answer', () => HttpResponse.json({ answer: null, sources: [], status_reason: 'no_relevant_sources' })],
      ['the request is rate limited', () => HttpResponse.json({ detail: 'Too many suggestions' }, { status: 429 })],
      ['the AI failed', () => HttpResponse.json({ answer: null, sources: [], status_reason: 'llm_error' })],
    ])('stays out of the way when %s', async (_, reply) => {
      const asked: string[] = []
      server.use(
        http.post(`${API_BASE_URL}/kb/suggest`, async ({ request }) => {
          asked.push(((await request.json()) as { text: string }).text)
          return reply()
        }),
      )
      const { user } = renderApp({ route: '/tickets/new', signedInAs: 'employee' })

      await user.type(await screen.findByLabelText('Title'), 'Need a second monitor')
      await user.type(screen.getByLabelText('Description'), 'My desk in the new office has no external monitor.')

      // One request after the employee stops typing, with the title and description.
      await waitFor(() =>
        expect(asked).toEqual(['Need a second monitor\n\nMy desk in the new office has no external monitor.']),
      )
      expect(screen.queryByRole('region', { name: 'Try this first' })).not.toBeInTheDocument()

      await user.click(screen.getByRole('button', { name: 'Submit ticket' }))
      expect(await screen.findByText(/was submitted/)).toBeInTheDocument()
    })
  })
})
