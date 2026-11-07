import type { User } from '../api/types'

/** Password for every mock account. Mock API only; the real backend seeds its own users. */
export const MOCK_PASSWORD = 'ticketsage'

/** One signed-in experience per role. Shown on the login page while the mock API is on. */
export const MOCK_USERS: User[] = [
  { id: 1, name: 'Alex Rivera', email: 'employee@ticketsage.test', role: 'employee', group_id: null },
  { id: 2, name: 'Sam Patel', email: 'agent@ticketsage.test', role: 'agent', group_id: 1 },
  { id: 3, name: 'Jordan Lee', email: 'admin@ticketsage.test', role: 'admin', group_id: null },
]
