/** Runtime settings read from VITE_* variables (see frontend/.env.example). */

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(
  /\/+$/,
  '',
)

/** Mock API is on unless explicitly turned off, so the UI works before the backend is ready. */
export const USE_MOCK_API = import.meta.env.VITE_USE_MOCK_API !== 'false'
