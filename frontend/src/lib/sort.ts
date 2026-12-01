export type SortDirection = 'asc' | 'desc'
export type SortState<Column extends string> = { column: Column; direction: SortDirection } | null

/** Click a column once to sort ascending, again to reverse. */
export function nextSort<Column extends string>(current: SortState<Column>, column: Column): SortState<Column> {
  return current?.column === column
    ? { column, direction: current.direction === 'asc' ? 'desc' : 'asc' }
    : { column, direction: 'asc' }
}
