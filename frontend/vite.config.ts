import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development the page runs on 5173 and passes /api calls to the Python server on 8000.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
})
