import { useQuery } from '@tanstack/react-query'

import { listGroups, ticketKeys } from './tickets'

/** Support groups (they rarely change, so they are fetched once) and a name lookup. */
export function useGroups() {
  const { data: groups = [] } = useQuery({ queryKey: ticketKeys.groups, queryFn: listGroups, staleTime: Infinity })

  function groupName(id: number | null): string | null {
    if (id === null) return null
    return groups.find((group) => group.id === id)?.name ?? `Group #${id}`
  }

  return { groups, groupName }
}
