import type { SortState } from '../../lib/sort'

/** A table header that sorts by its column, with ▲/▼ and aria-sort on the active one. */
export function SortableHeader<Column extends string>({
  children,
  column,
  sort,
  onSort,
}: {
  children: string
  column: Column
  sort: SortState<Column>
  onSort: (column: Column) => void
}) {
  const active = sort?.column === column
  const direction = active ? sort.direction : undefined
  return (
    <th
      scope="col"
      aria-sort={direction === 'asc' ? 'ascending' : direction === 'desc' ? 'descending' : 'none'}
      className="px-4 py-3"
    >
      <button type="button" className="inline-flex items-center gap-1 hover:text-slate-900" onClick={() => onSort(column)}>
        {children}
        {active && <span aria-hidden="true">{direction === 'asc' ? '▲' : '▼'}</span>}
      </button>
    </th>
  )
}
