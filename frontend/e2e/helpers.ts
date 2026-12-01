import { expect, type Page } from '@playwright/test'

/** Every seeded account (mock API and backend seed) uses this password. */
const PASSWORD = 'ticketsage'

/**
 * Sign in from the login page. Only the first sign-in of a test loads the page: with the
 * mock API, a reload would reset its in-memory data, so later sign-ins stay in the app.
 */
export async function signIn(page: Page, email: string): Promise<void> {
  if (!page.url().endsWith('/login')) await page.goto('/login')
  await page.getByLabel('Work email').fill(email)
  // exact: the Show password button's label also contains "Password".
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible()
}

export async function signOut(page: Page): Promise<void> {
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in to TicketSage' })).toBeVisible()
}
