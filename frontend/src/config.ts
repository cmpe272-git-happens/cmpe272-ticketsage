/** Runtime settings read from VITE_* variables (see frontend/.env.example). */

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(
  /\/+$/,
  '',
)

/** The real backend by default; set VITE_USE_MOCK_API=true to work on the UI without one. */
export const USE_MOCK_API = import.meta.env.VITE_USE_MOCK_API === 'true'
