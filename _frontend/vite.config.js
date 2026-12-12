import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// VITE_API_URL – adres backendu (np. http://localhost:8000). Bez niego aplikacja działa na mocku.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173 }
});
