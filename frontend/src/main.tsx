import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import './index.css'
import { App } from './App'
import { API_BASE_URL, USE_MOCK_API } from './config'

/** Start the mock API (src/mocks) before the first request, unless VITE_USE_MOCK_API=false. */
async function startMockApi() {
  if (!USE_MOCK_API) return
  const { worker } = await import('./mocks/browser')
  await worker.start({ onUnhandledFrame: 'bypass' })
}

startMockApi()
  .catch((error: unknown) => {
    // Some embedded browsers block service workers. Render anyway so the problem is visible.
    console.error(`[TicketSage] Mock API failed to start; requests will go to ${API_BASE_URL}.`, error)
  })
  .finally(() => {
    createRoot(document.getElementById('root')!).render(
      <StrictMode>
        <App />
      </StrictMode>,
    )
  })
