import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'

import { setToken } from '../api/client'
import { AppRoutes } from '../AppRoutes'
import { AuthProvider } from '../auth/AuthProvider'
import { db } from '../mocks/db'
import { MOCK_USERS } from '../mocks/accounts'

interface RenderAppOptions {
  /** Starting URL, e.g. "/tickets/new". */
  route?: string
  /** Start signed in as this mock role. */
  signedInAs?: 'employee' | 'agent' | 'admin'
}

const clients = new Set<QueryClient>()

/** Renders the whole app (routes, auth, React Query) at a given URL. */
export function renderApp({ route = '/', signedInAs }: RenderAppOptions = {}) {
  if (signedInAs) {
    const account = MOCK_USERS.find((user) => user.role === signedInAs)!
    setToken(db.tokenFor(account))
  }

  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  clients.add(queryClient)

  return {
    user: userEvent.setup(),
    ...render(
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <MemoryRouter initialEntries={[route]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </QueryClientProvider>,
    ),
  }
}

/**
 * Waits until no POST/PATCH a test started is still running. A test can pass on an
 * optimistic update while its request is in flight; without this, the request would land
 * after db.reset() and change the next test's data.
 */
export async function waitForPendingMutations(): Promise<void> {
  await waitFor(
    () => {
      for (const client of clients) {
        if (client.isMutating() > 0) throw new Error('A request from the last test is still running')
      }
    },
    { timeout: 5000 },
  )
  clients.clear()
}
