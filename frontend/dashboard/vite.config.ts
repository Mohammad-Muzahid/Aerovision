/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// In development the dashboard talks to the API through Vite's proxy, so no CORS or URLs in the code.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const api = env.AEROVISION_API_URL || 'http://127.0.0.1:8000'
  return {
    plugins: [react()],
    // the 3D view (three.js, ~0.9 MB) is its own lazily loaded chunk; every other page stays small
    build: { chunkSizeWarningLimit: 1000 },
    server: {
      port: 5173,
      strictPort: true,
      proxy: { '/api': api, '/health': api, '/ready': api },
    },
    test: {
      environment: 'jsdom',
      globals: true,
      setupFiles: ['./src/test/setup.ts'],
      css: false,
    },
  }
})
