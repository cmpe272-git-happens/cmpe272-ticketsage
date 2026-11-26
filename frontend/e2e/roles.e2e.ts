import { expect, type Page, test } from '@playwright/test'

import { signIn } from './helpers.ts'

function menu(page: Page) {
  return page.getByRole('navigation', { name: 'Main' }).getByRole('link')
}

test('each role gets its own home page and menu', async ({ page }) => {
  await signIn(page, 'employee1@ticketsage.local')
  await expect(page.getByRole('heading', { name: 'My tickets' })).toBeVisible()
  await expect(menu(page)).toHaveText(['My tickets', 'New ticket'])

  // Employees can't open the agent queue, even by typing its address.
  await page.goto('/queue')
  await expect(page.getByRole('heading', { name: "You don't have access to this page" })).toBeVisible()
})

test('the admin dashboard shows ticket volume and SLA health', async ({ page }) => {
  await signIn(page, 'admin1@ticketsage.local')
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
  for (const tile of ['Open tickets', 'SLA breaches', 'Resolved or closed']) {
    await expect(page.getByText(tile, { exact: true })).toBeVisible()
  }
  await expect(page.getByRole('heading', { name: 'Tickets by status' })).toBeVisible()
})
