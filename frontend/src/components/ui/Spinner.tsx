export function Spinner({ label = 'Loading' }: { label?: string }) {
  // <output> is a polite live region, so screen readers announce the label.
  return (
    <output className="flex items-center gap-3 text-sm text-slate-500">
      <span
        aria-hidden="true"
        className="size-5 animate-spin rounded-full border-2 border-slate-300 border-t-indigo-600"
      />
      <span>{label}…</span>
    </output>
  )
}
