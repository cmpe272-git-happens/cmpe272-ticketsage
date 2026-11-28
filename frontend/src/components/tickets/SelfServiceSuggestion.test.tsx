import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import { delay, http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'

import { setToken } from '../../api/client'
import { API_BASE_URL } from '../../config'
import { MOCK_USERS } from '../../mocks/accounts'
import { db } from '../../mocks/db'
import { server } from '../../test/server'
import { SelfServiceSuggestion } from './SelfServiceSuggestion'

const TEXT = 'Need a second monitor\n\nMy desk in the new office has no external monitor.'

function renderSuggestion(props: { text?: string; timeoutMs?: number } = {}) {
  const employee = MOCK_USERS.find((user) => user.role === 'employee')!
  setToken(db.tokenFor(employee))
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const onSolved = vi.fn<() => void>()
  const view = render(
    <QueryClientProvider client={client}>
      <SelfServiceSuggestion text={props.text ?? TEXT} onSolved={onSolved} timeoutMs={props.timeoutMs} />
    </QueryClientProvider>,
  )
  return { ...view, onSolved, client }
}

const NO_MATCH = 'No quick fix found in the knowledge base. Submit the ticket and the team will pick it up.'

describe('SelfServiceSuggestion', () => {
  it('says so when a finished search found nothing (#183)', async () => {
    // The mock finds nothing for this text (no keyword matches).
    renderSuggestion({ text: 'The air conditioning on floor 3 is far too cold.' })

    expect(await screen.findByText(NO_MATCH)).toBeInTheDocument()
    expect(screen.queryByText(/Looking for a quick fix/)).not.toBeInTheDocument()
  })

  it.each([
    ['the AI failed', () => HttpResponse.json({ answer: null, sources: [], status_reason: 'llm_error' })],
    ['the request is rate limited', () => HttpResponse.json({ detail: 'Too many' }, { status: 429 })],
    ['it timed out', () => HttpResponse.json({ answer: null, sources: [], status_reason: 'timed_out' })],
    [
      'the text was blocked',
      () => HttpResponse.json({ answer: null, sources: [], status_reason: 'possible_prompt_injection' }),
    ],
  ])('stays silent when %s', async (_, reply) => {
    let asked = 0
    server.use(
      http.post(`${API_BASE_URL}/kb/suggest`, () => {
        asked += 1
        return reply()
      }),
    )
    renderSuggestion()

    await waitFor(() => expect(asked).toBe(1))
    await waitFor(() => expect(screen.queryByText(/Looking for a quick fix/)).not.toBeInTheDocument())
    expect(screen.queryByText(NO_MATCH)).not.toBeInTheDocument()
  })

  it('replaces the message when new text finds an answer', async () => {
    const { rerender, client, onSolved } = renderSuggestion({ text: 'The air conditioning on floor 3 is far too cold.' })
    expect(await screen.findByText(NO_MATCH)).toBeInTheDocument()

    rerender(
      <QueryClientProvider client={client}>
        <SelfServiceSuggestion text="My VPN keeps disconnecting at home." onSolved={onSolved} />
      </QueryClientProvider>,
    )

    // Gone as soon as the text changes, before the new search.
    expect(screen.queryByText(NO_MATCH)).not.toBeInTheDocument()
    expect(await screen.findByRole('region', { name: 'Try this first' })).toHaveTextContent('KB-0001')
    expect(screen.queryByText(NO_MATCH)).not.toBeInTheDocument()
  })

  it('stops waiting after the time limit and shows nothing (#184)', async () => {
    server.use(
      http.post(`${API_BASE_URL}/kb/suggest`, async () => {
        await delay('infinite')
        return HttpResponse.json({})
      }),
    )
    renderSuggestion({ timeoutMs: 300 })

    expect(await screen.findByText(/Looking for a quick fix/)).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.queryByText(/Looking for a quick fix/)).not.toBeInTheDocument(),
    )
    expect(screen.queryByRole('region', { name: 'Try this first' })).not.toBeInTheDocument()
  })
})
