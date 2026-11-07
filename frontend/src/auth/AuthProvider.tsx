import { useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useCallback, useEffect, useMemo, useState } from 'react'

import { getCurrentUser, login as loginRequest } from '../api/auth'
import { clearToken, getToken, setToken, UNAUTHORIZED_EVENT } from '../api/client'
import type { LoginRequest, User } from '../api/types'
import { AuthContext, type AuthState } from './useAuth'

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<AuthState['status']>(() => (getToken() ? 'loading' : 'ready'))
  const [signedOut, setSignedOut] = useState(false)

  // Restore the session from a saved token.
  useEffect(() => {
    if (!getToken()) return
    let cancelled = false
    getCurrentUser()
      .then((me) => {
        if (!cancelled) setUser(me)
      })
      .catch(() => clearToken())
      .finally(() => {
        if (!cancelled) setStatus('ready')
      })
    return () => {
      cancelled = true
    }
  }, [])

  // The API client fires this when the token is rejected (expired or revoked).
  useEffect(() => {
    const onUnauthorized = () => {
      setUser(null)
      queryClient.clear()
    }
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized)
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized)
  }, [queryClient])

  const login = useCallback(async (credentials: LoginRequest) => {
    const { access_token, user: signedIn } = await loginRequest(credentials)
    setToken(access_token)
    setUser(signedIn)
    setSignedOut(false)
  }, [])

  const logout = useCallback(() => {
    clearToken()
    setUser(null)
    setSignedOut(true)
    queryClient.clear()
  }, [queryClient])

  const value = useMemo(
    () => ({ user, status, signedOut, login, logout }),
    [user, status, signedOut, login, logout],
  )

  return <AuthContext value={value}>{children}</AuthContext>
}
