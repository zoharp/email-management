import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev: frontend on 3040 (reachable from your phone on the same Wi-Fi), API proxied to the backend on 8040.
export default defineConfig({
  plugins: [react()],
  server: { port: 3040, host: true, proxy: { '/api': 'http://127.0.0.1:8040' } },
})
