import { defineConfig } from '@playwright/test'

/**
 * End-to-end tests in a real browser (e2e/*.e2e.ts, #87).
 *
 * By default Playwright starts the app on port 5174 with the in-browser mock API, so no
 * backend is needed. To run the same tests against a running stack (for example Docker
 * Compose, with the AI and notification workers), set E2E_BASE_URL=http://localhost:5173.
 *
 * Browser: Playwright's Chromium (`npx playwright install chromium` once), or an installed
 * browser with E2E_CHANNEL=msedge or E2E_CHANNEL=chrome.
 */
const baseURL = process.env.E2E_BASE_URL ?? 'http://localhost:5174'

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.e2e.ts',
  // The tests share accounts (and, on a real stack, a database), so run them one at a time.
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  // On a real stack the AI worker takes a few seconds (up to a minute without SQS).
  timeout: 150_000,
  expect: { timeout: 10_000 },
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL,
    channel: process.env.E2E_CHANNEL || undefined,
    viewport: { width: 1280, height: 900 },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        command: 'npm run dev -- --port 5174',
        url: baseURL,
        reuseExistingServer: !process.env.CI,
        env: { VITE_USE_MOCK_API: 'true' },
      },
})
