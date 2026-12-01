import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In dev, forward API calls to the Flask gateway (docker compose exposes it on :5000).
const gateway = process.env.GATEWAY_URL ?? 'http://localhost:5000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': gateway },
  },
})
