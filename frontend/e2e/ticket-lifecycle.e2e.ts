import { expect, test } from '@playwright/test'

import { signIn, signOut } from './helpers.ts'

test('an employee files a ticket; an agent accepts the AI triage and resolves it', async ({ page }) => {
  // Unique, so the test can find its ticket on a real stack with other data.
  const title = `VPN drops every few minutes (${Date.now()})`

  await test.step('employee files an incident', async () => {
    await signIn(page, 'employee1@ticketsage.local')
    await expect(page.getByRole('heading', { name: 'My tickets' })).toBeVisible()
    await page.getByRole('link', { name: 'New ticket' }).first().click()
    await page.getByLabel('Title').fill(title)
    await page.getByLabel('Description').fill('GlobalProtect disconnects about every five minutes when I work from home.')
    await page.getByRole('button', { name: 'Submit ticket' }).click()
    await expect(page.getByText(/Ticket .+ was submitted/)).toBeVisible()
    await expect(page.getByRole('row').filter({ hasText: title })).toContainText('New')
    await signOut(page)
  })

  await test.step('agent accepts the AI suggestion', async () => {
    await signIn(page, 'agent1@ticketsage.local')
    await expect(page.getByRole('heading', { name: 'Queue' })).toBeVisible()
    await page.getByRole('link', { name: title }).click()
    const ai = page.getByRole('region', { name: 'AI triage' })
    // The AI works in the background; the panel polls until its suggestion is ready.
    const accept = ai.getByRole('button', { name: 'Accept suggestion' })
    await expect(accept).toBeVisible({ timeout: 120_000 })
    await expect(ai.getByText('Network & VPN')).toBeVisible()
    await accept.click()
    await expect(ai.getByText(/Accepted\s+by\s+you/)).toBeVisible()
    await expect(page.getByRole('region', { name: 'Details' })).toContainText('Network & VPN')
  })

  await test.step('agent works and resolves the ticket', async () => {
    await page.getByRole('button', { name: 'Assign to me' }).click()
    await page.getByRole('button', { name: 'Start work' }).click()
    const reply = 'Please sign out of the VPN app and sign in again with your current password.'
    await page.getByLabel('Add a comment').fill(reply)
    await page.getByRole('button', { name: 'Add comment' }).click()
    await expect(page.getByText(reply)).toBeVisible()
    await page.getByRole('button', { name: 'Resolve' }).click()
    await expect(page.getByRole('button', { name: 'Close' })).toBeVisible()
    await signOut(page)
  })

  await test.step('employee sees it resolved and is notified', async () => {
    await signIn(page, 'employee1@ticketsage.local')
    await expect(page.getByRole('row').filter({ hasText: title })).toContainText('Resolved')
    // Notifications come from the notification worker on a real stack, so allow it a moment.
    const bell = page.getByRole('button', { name: /^Notifications/ })
    await expect(bell).toHaveAccessibleName(/unread/, { timeout: 60_000 })
    await bell.click()
    await expect(page.getByText(/Your ticket .+ was resolved/).first()).toBeVisible()
  })
})
