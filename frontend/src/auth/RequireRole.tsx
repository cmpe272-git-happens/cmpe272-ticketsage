import type { ReactNode } from 'react'
import { Link } from 'react-router'

import type { Role } from '../api/types'
import { buttonClasses } from '../components/ui/buttonClasses'
import { ROLE_LABELS } from '../lib/labels'
import { homePath } from './roles'
import { useAuth } from './useAuth'

/** Shows a page only to the given roles. The API enforces the same rule with 403s. */
export function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user } = useAuth()

  if (!user || !roles.includes(user.role)) {
    const allowed = roles.map((role) => ROLE_LABELS[role].toLowerCase() + 's').join(' and ')
    return (
      <div className="mx-auto max-w-md rounded-xl border border-slate-200 bg-white px-6 py-12 text-center shadow-sm">
        <h1 className="text-lg font-semibold text-slate-900">You don't have access to this page</h1>
        <p className="mt-1 text-sm text-slate-500">This page is only for {allowed}.</p>
        {user && (
          <Link to={homePath(user.role)} className={buttonClasses('primary', 'mt-4')}>
            Go to your home page
          </Link>
        )}
      </div>
    )
  }

  return children
}
