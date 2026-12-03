import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Dev: `npm run dev` here and `uvicorn pramana.api:app --port 8000` in the repo root; /api is proxied.
// Build: `npm run build` -> web/dist, served by pramana/api.py from the same origin.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
