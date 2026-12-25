import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    // Same path as in Docker, where nginx forwards /api (see nginx.conf).
    proxy: { '/api': process.env.API_URL ?? 'http://localhost:8092' },
  },
  test: { environment: 'jsdom', globals: true },
});
