import { createContext, useContext } from 'react'

import type { LoginRequest, User } from '../api/types'

export interface AuthState {
  user: User | null
  /** "loading" while a saved token is being checked on startup. */
  status: 'loading' | 'ready'
  /** True after the user clicks Sign out (as opposed to a session that expired). */
  signedOut: boolean
  login: (credentials: LoginRequest) => Promise<void>
  logout: () => void
}

export const AuthContext = createContext<AuthState | null>(null)

export function useAuth(): AuthState {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth must be used inside <AuthProvider>')
  return auth
}
