import '@testing-library/jest-dom/vitest'

import { cleanup, configure } from '@testing-library/react'
import { afterAll, afterEach, beforeAll } from 'vitest'

import { db } from '../mocks/db'
import { waitForPendingMutations } from './renderApp'
import { server } from './server'

// CI runners are slower than laptops; give findBy*/waitFor more than the default 1 second.
configure({ asyncUtilTimeout: 3000 })

beforeAll(() => server.listen({ onUnhandledFrame: 'error' }))

afterEach(async () => {
  await waitForPendingMutations()
  cleanup()
  server.resetHandlers()
  db.reset()
  localStorage.clear()
})

afterAll(() => server.close())
