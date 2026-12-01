import { type FormEvent, useState } from 'react'
import { Navigate, useLocation } from 'react-router'

import { ApiError } from '../api/client'
import { homePath } from '../auth/roles'
import { useAuth } from '../auth/useAuth'
import { Alert } from '../components/ui/Alert'
import { Button } from '../components/ui/Button'
import { TextField } from '../components/ui/fields'
import { USE_MOCK_API } from '../config'
import { ROLE_LABELS } from '../lib/labels'
import { DEMO_ACCOUNTS, MOCK_PASSWORD } from '../mocks/accounts'

interface FieldErrors {
  email?: string
  password?: string
}

function validate(email: string, password: string): FieldErrors {
  const errors: FieldErrors = {}
  if (!email.trim()) errors.email = 'Enter your work email.'
  else if (!/^\S+@\S+\.\S+$/.test(email.trim())) errors.email = 'Enter a valid email address.'
  if (!password) errors.password = 'Enter your password.'
  return errors
}

export function LoginPage() {
  const { user, login } = useAuth()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  if (user) {
    const from = (location.state as { from?: string } | null)?.from
    return <Navigate to={from && from !== '/login' ? from : homePath(user.role)} replace />
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const errors = validate(email, password)
    setFieldErrors(errors)
    setFormError(null)
    if (Object.keys(errors).length > 0) return

    setSubmitting(true)
    try {
      await login({ email: email.trim(), password })
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : 'Sign-in failed. Please try again.')
      setSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <img src="/favicon.svg" alt="" className="mx-auto size-12" />
          <h1 className="mt-4 text-2xl font-semibold tracking-tight text-slate-900">
            Sign in to TicketSage
          </h1>
          <p className="mt-1 text-sm text-slate-500">IT help for employees, agents and admins</p>
        </div>

        <form
          noValidate
          onSubmit={handleSubmit}
          className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
        >
          {formError && <Alert tone="error">{formError}</Alert>}

          <TextField
            label="Work email"
            type="email"
            autoComplete="username"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value)
              setFieldErrors((current) => ({ ...current, email: undefined }))
            }}
            error={fieldErrors.email}
          />
          <TextField
            label="Password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="current-password"
            value={password}
            onChange={(event) => {
              setPassword(event.target.value)
              setFieldErrors((current) => ({ ...current, password: undefined }))
            }}
            error={fieldErrors.password}
            trailing={
              <button
                type="button"
                onClick={() => setShowPassword((shown) => !shown)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                aria-pressed={showPassword}
                className="rounded-md px-2 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-50 focus-visible:outline-2 focus-visible:outline-indigo-600"
              >
                {showPassword ? 'Hide' : 'Show'}
              </button>
            }
          />

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? 'Signing in…' : 'Sign in'}
          </Button>
        </form>

        {USE_MOCK_API && (
          <section
            aria-labelledby="demo-accounts"
            className="rounded-xl border border-dashed border-slate-300 bg-white/60 p-4"
          >
            <h2 id="demo-accounts" className="text-sm font-medium text-slate-700">
              Demo accounts (mock API)
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Password for all: <code className="font-mono">{MOCK_PASSWORD}</code>. Click one to fill
              the form.
            </p>
            <ul className="mt-3 grid gap-2 sm:grid-cols-3">
              {DEMO_ACCOUNTS.map((account) => (
                <li key={account.id}>
                  <button
                    type="button"
                    onClick={() => {
                      setEmail(account.email)
                      setPassword(MOCK_PASSWORD)
                      setFieldErrors({})
                      setFormError(null)
                    }}
                    className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-xs hover:border-indigo-300 hover:bg-indigo-50"
                  >
                    <span className="block font-medium text-slate-800">{ROLE_LABELS[account.role]}</span>
                    <span className="block truncate text-slate-500">{account.email}</span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  )
}
