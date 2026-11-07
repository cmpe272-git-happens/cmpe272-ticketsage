import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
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

/** Renders the whole app (routes, auth, React Query) at a given URL. */
export function renderApp({ route = '/', signedInAs }: RenderAppOptions = {}) {
  if (signedInAs) {
    const account = MOCK_USERS.find((user) => user.role === signedInAs)!
    setToken(db.tokenFor(account))
  }

  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })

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
