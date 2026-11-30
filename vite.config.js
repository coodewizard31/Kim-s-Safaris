import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { releasePages } from './build/release-pages.mjs'

export default defineConfig({
  appType: 'mpa',
  plugins: [react(), releasePages({
    origin: process.env.PUBLIC_SITE_ORIGIN || 'https://kimsafaris.com',
    indexing: process.env.SITE_INDEXING_ENABLED === 'true',
  })],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
