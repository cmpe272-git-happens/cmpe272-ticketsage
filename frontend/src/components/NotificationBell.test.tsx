import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderApp } from '../test/renderApp'

async function openPanel(user: ReturnType<typeof renderApp>['user'], unread: number) {
  await user.click(await screen.findByRole('button', { name: `Notifications, ${unread} unread` }))
  return within(screen.getByRole('region', { name: 'Notifications' }))
}

describe('NotificationBell', () => {
  it('shows the unread count and lists notifications newest first', async () => {
    const { user } = renderApp({ route: '/tickets', signedInAs: 'employee' })

    const panel = await openPanel(user, 2)

    const messages = panel.getAllByRole('listitem').map((item) => item.querySelector('span span')!.textContent)
    expect(messages).toEqual([
      'New comment on your ticket #1. (unread)',
      'Your ticket #1 is now in progress. (unread)',
      'We received your ticket #1 "VPN not connecting after password change".',
      'Your ticket #3 was resolved.',
    ])
  })

  it('opens the ticket and marks the notification as read', async () => {
    const { user } = renderApp({ route: '/tickets', signedInAs: 'employee' })
    const panel = await openPanel(user, 2)

    await user.click(panel.getByRole('link', { name: /New comment on your ticket #1/ }))

    expect(await screen.findByRole('heading', { name: 'VPN not connecting after password change' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Notifications' })).not.toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Notifications, 1 unread' })).toBeInTheDocument()
  })

  it('marks everything as read', async () => {
    const { user } = renderApp({ route: '/tickets', signedInAs: 'employee' })
    const panel = await openPanel(user, 2)

    await user.click(panel.getByRole('button', { name: 'Mark all as read' }))

    expect(await screen.findByRole('button', { name: 'Notifications' })).toBeInTheDocument()
    expect(panel.queryByText(/\(unread\)/)).not.toBeInTheDocument()
    expect(panel.queryByRole('button', { name: 'Mark all as read' })).not.toBeInTheDocument()
  })

  it('closes on Escape and gives focus back to the bell', async () => {
    const { user } = renderApp({ route: '/tickets', signedInAs: 'employee' })
    await openPanel(user, 2)

    await user.keyboard('{Escape}')

    expect(screen.queryByRole('region', { name: 'Notifications' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Notifications, 2 unread' })).toHaveFocus()
  })

  it("says you're all caught up when there is nothing", async () => {
    const { user } = renderApp({ route: '/dashboard', signedInAs: 'admin' })
    await screen.findByRole('heading', { name: 'Dashboard' })

    await user.click(screen.getByRole('button', { name: 'Notifications' }))

    expect(await screen.findByText("You're all caught up.")).toBeInTheDocument()
  })
})
