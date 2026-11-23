import type { Role, SupportGroup, User } from '../api/types'

/** Password for every mock account, the same as the backend's seed.py. */
export const MOCK_PASSWORD = 'ticketsage'

/**
 * Same emails, ids and groups as backend/seed.py, so switching VITE_USE_MOCK_API off keeps
 * the same logins working. (The seed creates employee1..3, agent1..3 and admin1..3.)
 */
export const MOCK_GROUPS: SupportGroup[] = [
  { id: 1, name: 'Network Ops' },
  { id: 2, name: 'Service Desk' },
  { id: 3, name: 'Cloud' },
  { id: 4, name: 'Identity & Access' },
]

export const MOCK_USERS: User[] = [
  { id: 1, name: 'Demo Employee 1', email: 'employee1@ticketsage.local', role: 'employee', group_id: null },
  { id: 2, name: 'Demo Employee 2', email: 'employee2@ticketsage.local', role: 'employee', group_id: null },
  { id: 4, name: 'Demo Agent 1', email: 'agent1@ticketsage.local', role: 'agent', group_id: 2 },
  { id: 5, name: 'Demo Agent 2', email: 'agent2@ticketsage.local', role: 'agent', group_id: 2 },
  { id: 7, name: 'Demo Admin 1', email: 'admin1@ticketsage.local', role: 'admin', group_id: 4 },
]

/** One account per role, shown on the login page while the mock API is on. */
export const DEMO_ACCOUNTS: User[] = (['employee', 'agent', 'admin'] as Role[]).map(
  (role) => MOCK_USERS.find((user) => user.role === role)!,
)
