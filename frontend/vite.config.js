import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const backendUrl = process.env.VITE_BACKEND_URL || 'http://127.0.0.1:8000'
const proxy = Object.fromEntries(
  ['/api', '/admin', '/static'].map((path) => [path, { target: backendUrl }]),
)

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy,
  },
  preview: { proxy },
})
