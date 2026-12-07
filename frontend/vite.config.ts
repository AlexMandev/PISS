import react from '@vitejs/plugin-react'
import { defineConfig, type ProxyOptions } from 'vite'

const backend = process.env.DRONEDASH_BACKEND ?? 'http://localhost:8080'

const proxy: Record<string, ProxyOptions> = {
  '/api': { target: backend, changeOrigin: true },
  '/ogc': { target: backend, changeOrigin: true },
  '/FROST-Server': { target: backend, changeOrigin: true },
}

export default defineConfig({
  plugins: [react()],
  server: { proxy },
  preview: { proxy },
  build: {
    // maplibre-gl alone is ~1 MB minified; it is still split from the lazily loaded pages.
    chunkSizeWarningLimit: 1400,
  },
})
