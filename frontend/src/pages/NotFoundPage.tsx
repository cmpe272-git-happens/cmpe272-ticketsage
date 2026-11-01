import { Link } from 'react-router'

import { buttonClasses } from '../components/ui/buttonClasses'

export function NotFoundPage() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 px-4 text-center">
      <p className="font-mono text-sm font-semibold text-indigo-600">404</p>
      <h1 className="text-2xl font-semibold text-slate-900">Page not found</h1>
      <p className="text-sm text-slate-500">The page you are looking for does not exist or has moved.</p>
      <Link to="/tickets" className={buttonClasses('primary')}>
        Back to my tickets
      </Link>
    </div>
  )
}
