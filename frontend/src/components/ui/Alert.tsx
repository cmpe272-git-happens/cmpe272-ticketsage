import type { ReactNode } from 'react'

type Tone = 'error' | 'success' | 'info'

const tones: Record<Tone, string> = {
  error: 'border-red-200 bg-red-50 text-red-800',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  info: 'border-sky-200 bg-sky-50 text-sky-800',
}

interface AlertProps {
  tone?: Tone
  children: ReactNode
  /** Optional trailing control, such as a retry or dismiss button. */
  action?: ReactNode
}

export function Alert({ tone = 'info', children, action }: AlertProps) {
  // Errors interrupt screen readers; success and info messages wait their turn.
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={`flex items-start justify-between gap-4 rounded-lg border px-4 py-3 text-sm ${tones[tone]}`}
    >
      <div>{children}</div>
      {action}
    </div>
  )
}
