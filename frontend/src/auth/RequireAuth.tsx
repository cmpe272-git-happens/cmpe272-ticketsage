import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { Spinner } from '../components/ui/Spinner'
import { useAuth } from './useAuth'

/** Renders its children for signed-in users and sends everyone else to /login. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, status, signedOut } = useAuth()
  const location = useLocation()

  if (status === 'loading') {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner label="Loading your session" />
      </div>
    )
  }

  if (!user) {
    // Remember the page so sign-in can return to it, except after an explicit sign-out:
    // the next person to sign in should not land on the previous user's page.
    return (
      <Navigate to="/login" replace state={signedOut ? undefined : { from: location.pathname }} />
    )
  }

  return children
}
