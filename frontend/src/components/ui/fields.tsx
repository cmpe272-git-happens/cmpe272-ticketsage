/** Labelled form controls with hint and error text wired up for screen readers. */

import {
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
  useId,
} from 'react'

const control =
  'block w-full rounded-lg border bg-white px-3 py-2 text-sm text-slate-900 shadow-sm ' +
  'placeholder:text-slate-400 focus:outline-2 focus:outline-offset-0 focus:outline-indigo-600'

interface FieldProps {
  label: string
  hint?: string
  error?: string
}

/** Shared wrapper: renders the label, hint and error, and gives the control its a11y props. */
function Field({
  label,
  hint,
  error,
  children,
}: FieldProps & { children: (a11y: ControlA11y) => ReactNode }) {
  const id = useId()
  const hintId = `${id}-hint`
  const errorId = `${id}-error`
  const describedBy = [hint && hintId, error && errorId].filter(Boolean).join(' ') || undefined

  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium text-slate-700">
        {label}
      </label>
      {children({
        id,
        'aria-invalid': error ? true : undefined,
        'aria-describedby': describedBy,
        className: `${control} ${error ? 'border-red-400' : 'border-slate-300'}`,
      })}
      {hint && !error && (
        <p id={hintId} className="text-xs text-slate-500">
          {hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="text-xs font-medium text-red-600">
          {error}
        </p>
      )}
    </div>
  )
}

interface ControlA11y {
  id: string
  'aria-invalid'?: true
  'aria-describedby'?: string
  className: string
}

export function TextField({
  label,
  hint,
  error,
  trailing,
  ...props
}: FieldProps & InputHTMLAttributes<HTMLInputElement> & {
  /** A small control shown inside the right edge of the input, such as a show-password button. */
  trailing?: ReactNode
}) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(a11y) =>
        trailing ? (
          <div className="relative">
            {/* Hide Edge's built-in password reveal so the field has one toggle, not two. */}
            <input {...props} {...a11y} className={`${a11y.className} pr-16 [&::-ms-reveal]:hidden`} />
            <div className="absolute inset-y-0 right-0 flex items-center pr-1.5">{trailing}</div>
          </div>
        ) : (
          <input {...props} {...a11y} />
        )
      }
    </Field>
  )
}

export function TextAreaField({
  label,
  hint,
  error,
  ...props
}: FieldProps & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(a11y) => <textarea {...props} {...a11y} />}
    </Field>
  )
}

export function SelectField({
  label,
  hint,
  error,
  children,
  ...props
}: FieldProps & SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(a11y) => (
        <select {...props} {...a11y}>
          {children}
        </select>
      )}
    </Field>
  )
}
