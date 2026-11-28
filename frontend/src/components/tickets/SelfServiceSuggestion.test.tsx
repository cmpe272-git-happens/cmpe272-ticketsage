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

describe('SelfServiceSuggestion', () => {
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
