import { expect, test } from '@playwright/test'

import { signIn } from './helpers.ts'

test('an agent filters and sorts the queue', async ({ page }) => {
  await signIn(page, 'agent1@ticketsage.local')
  await expect(page.getByRole('heading', { name: 'Queue' })).toBeVisible()

  await page.getByLabel('Priority').selectOption('high')
  await expect(page.getByRole('status')).toContainText('2 open')

  const rows = page.getByRole('table').getByRole('row')
  await expect(rows).toHaveCount(3)
  await expect(rows.nth(1)).toContainText('INC-1006')
  await expect(rows.nth(2)).toContainText('INC-1001')

  await page.getByRole('button', { name: 'Clear filters' }).click()
  await expect(page.getByRole('status')).toContainText('6 open')

  const priorityHeader = page.getByRole('columnheader', { name: 'Priority' })
  await priorityHeader.getByRole('button', { name: 'Priority' }).click()
  await expect(priorityHeader).toHaveAttribute('aria-sort', 'ascending')
  await expect(rows.nth(1)).toContainText('High')

  await priorityHeader.getByRole('button', { name: /Priority/ }).click()
  await expect(priorityHeader).toHaveAttribute('aria-sort', 'descending')
  await expect(rows.nth(1)).toContainText('Pending triage')
})

