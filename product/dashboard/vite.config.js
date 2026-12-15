import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const dashboardDir = path.dirname(fileURLToPath(import.meta.url))

// Backend target for the dev proxy. Defaults to the docker-compose service
// name; set VITE_PROXY_TARGET=http://localhost:8000 to run the dev server on
// the host against a backend reachable at localhost (no CORS, same-origin).
const backend = process.env.VITE_PROXY_TARGET || 'http://backend:8000'
const renderer = process.env.VITE_RENDER_TARGET || 'http://renderer:3100'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    // Subtle's source is served from /subtle, outside /app/node_modules.
    // Resolve its shared runtime packages from the dashboard installation.
    dedupe: ['react', 'react-dom', 'remotion', '@remotion/layout-utils'],
    alias: {
      // The browser preview imports Subtle's upstream React renderer directly.
      '@subtle': path.resolve(dashboardDir, '../subtle/template/src'),
    },
  },
  build: {
    rollupOptions: {
      input: {
        main: 'index.html',
      },
    },
  },
  server: {
    allowedHosts: ['localhost', '127.0.0.1'],
    fs: {
      // The live Subtle caption renderer is linked from the sibling source
      // checkout mounted at /subtle in the local Compose frontend.
      allow: [dashboardDir, path.resolve(dashboardDir, '../subtle')],
    },
    proxy: {
      // Preserve the local browser Host header. The product's settings and
      // posting endpoints use it to reject cross-site requests.
      '/api': { target: backend, changeOrigin: false },
      '/videos': { target: backend, changeOrigin: false },
      '/thumbnails': { target: backend, changeOrigin: false },
      '/gallery': { target: backend, changeOrigin: false },
      '/video': { target: backend, changeOrigin: false },
      '/render': { target: renderer, changeOrigin: true },
    }
  }
})
