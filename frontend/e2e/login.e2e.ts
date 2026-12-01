import { expect, test } from '@playwright/test'

test('a demo account fills the form and keeps the password shown (#208)', async ({ page }) => {
  test.skip(Boolean(process.env.E2E_BASE_URL), 'Demo accounts only show on the mock API')

  await page.goto('/login')
  const password = page.getByLabel('Password', { exact: true })

  await page.getByRole('button', { name: 'Show password' }).click()
  await page.getByRole('button', { name: /employee1@ticketsage\.local/ }).click()

  await expect(page.getByLabel('Work email')).toHaveValue('employee1@ticketsage.local')
  await expect(password).toHaveValue('ticketsage')
  await expect(password).toHaveAttribute('type', 'text')
  await expect(page.getByRole('button', { name: 'Hide password' })).toHaveAttribute('aria-pressed', 'true')

  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'My tickets' })).toBeVisible()
})
