import { describe, expect, it } from 'vitest'

import { MOCK_USERS } from './accounts'
import { db } from './db'

const user = (id: number) => MOCK_USERS.find((account) => account.id === id)!
const employee1 = user(1)
const employee2 = user(2)
const agent1 = user(4)
const agent2 = user(5)
const messages = (id: number) => db.notificationsFor(user(id)).map((notification) => notification.message)

/** The mock must follow the notification worker's rules (docs/events.md). */
describe('mock notifications', () => {
  it('confirms a new ticket to its requester', () => {
    const ticket = db.createTicket(
      { type: 'incident', title: 'Printer jams', description: 'Jams on every job', category: null, priority: null },
      employee1,
    )

    expect(messages(1)[0]).toBe(`We received your ticket #${ticket.id} "Printer jams".`)
  })

  it('tells the requester and the new assignee, but never the person who acted', () => {
    db.updateTicket(4, { assignee_id: agent1.id, status: 'assigned' }, agent1)

    expect(messages(2).slice(0, 2)).toEqual(['Your ticket #4 is now assigned.', 'Your ticket #4 was assigned to a support agent.'])
    expect(messages(4)).not.toContain('Ticket #4 was assigned to you.')

    db.updateTicket(4, { assignee_id: agent2.id }, agent1)
    expect(messages(5)[0]).toBe('Ticket #4 was assigned to you.')
  })

  it('uses the outcome message when a ticket is resolved', () => {
    db.updateTicket(1, { status: 'resolved' }, agent1)

    expect(messages(1)[0]).toBe('Your ticket #1 was resolved.')
  })

  it('keeps internal notes from the requester', () => {
    const before = messages(1).length

    db.addComment(1, 'Checking the gateway', true, agent2)
    expect(messages(1)).toHaveLength(before)
    expect(messages(4)[0]).toBe('New comment on ticket #1.')

    db.addComment(1, 'Please restart the VPN app', false, agent2)
    expect(messages(1)[0]).toBe('New comment on your ticket #1.')
  })

  it('only lets people read their own notifications', () => {
    const someoneElses = db.notificationsFor(employee2)[0]

    expect(() => db.markNotificationRead(someoneElses.id, employee1)).toThrow('Notification not found')
  })
})
