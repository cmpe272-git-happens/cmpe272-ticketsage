import { useMutation, useQueryClient } from '@tanstack/react-query'

import { ticketKeys, updateTicket } from '../../api/tickets'
import type { TicketUpdate } from '../../api/types'

/** PATCH a ticket, show the result right away, then refresh lists, queues and stats. */
export function useUpdateTicket(ticketId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (changes: TicketUpdate) => updateTicket(ticketId, changes),
    onSuccess: (ticket) => {
      queryClient.setQueryData(ticketKeys.detail(ticketId), ticket)
      void queryClient.invalidateQueries({ queryKey: ticketKeys.all })
    },
  })
}
