import { Link, NavLink, Outlet } from 'react-router'

import { homePath, NAV_ITEMS } from '../auth/roles'
import { useAuth } from '../auth/useAuth'
import { ROLE_LABELS } from '../lib/labels'
import { NotificationBell } from './NotificationBell'
import { Button } from './ui/Button'

function navLinkClass({ isActive }: { isActive: boolean }): string {
  const base = 'rounded-md px-3 py-2 text-sm font-medium transition-colors'
  return isActive
    ? `${base} bg-indigo-50 text-indigo-700`
    : `${base} text-slate-600 hover:bg-slate-100 hover:text-slate-900`
}

/** App shell for signed-in pages: header with navigation and the user menu. */
export function Layout() {
  const { user, logout } = useAuth()

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3 sm:px-6">
          <Link
            to={user ? homePath(user.role) : '/'}
            className="flex items-center gap-2 font-semibold text-slate-900"
          >
            <img src="/favicon.svg" alt="" className="size-7" />
            TicketSage
          </Link>

          <nav aria-label="Main" className="flex flex-1 flex-wrap items-center gap-1">
            {user &&
              NAV_ITEMS[user.role].map((item) => (
                <NavLink key={item.to} to={item.to} end className={navLinkClass}>
                  {item.label}
                </NavLink>
              ))}
          </nav>

          {user && (
            <div className="flex items-center gap-3">
              <NotificationBell />
              <div className="text-right leading-tight">
                <p className="text-sm font-medium text-slate-900">{user.name}</p>
                <p className="text-xs text-slate-500">{ROLE_LABELS[user.role]}</p>
              </div>
              <Button variant="secondary" onClick={logout}>
                Sign out
              </Button>
            </div>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        <Outlet />
      </main>
    </div>
  )
}
