import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    // The backend's CORS_ORIGINS allows http://localhost:5173 only, so fail loudly
    // instead of silently moving to another port.
    strictPort: true,
    // File-change events don't reach containers from bind mounts on Windows and macOS
    // Docker Desktop, so Docker Compose turns on polling (VITE_DEV_POLLING=true).
    watch: process.env.VITE_DEV_POLLING === 'true' ? { usePolling: true, interval: 300 } : undefined,
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
  },
})
