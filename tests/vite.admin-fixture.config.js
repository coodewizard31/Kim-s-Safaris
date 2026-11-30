import { mergeConfig } from 'vite'
import { fileURLToPath } from 'node:url'
import baseConfig from '../vite.config.js'

const apiPort = Number(process.env.KIMS_E2E_API_PORT || 8013)
const webPort = Number(process.env.KIMS_E2E_WEB_PORT || 5178)

// Local fixture builds contain mock authentication. NEVER deploy dist-e2e.
export default mergeConfig(baseConfig, {
  envDir: false,
  define: { 'import.meta.env.VITE_API_ORIGIN': JSON.stringify('') },
  resolve: { alias: [{
    find: /^(?:\.\/lib\/supabase\.js|\.\/supabase\.js|\/src\/lib\/supabase\.js)$/,
    replacement: fileURLToPath(new URL('./admin-fixture-auth.js', import.meta.url)),
  }] },
  build: { outDir: 'dist-e2e' },
  server: {
    host: '127.0.0.1', port: webPort, strictPort: true,
    proxy: { '/api': { target: `http://127.0.0.1:${apiPort}` } },
  },
  preview: {
    host: '127.0.0.1', port: webPort, strictPort: true,
    proxy: { '/api': { target: `http://127.0.0.1:${apiPort}`, rewrite: path => path.replace(/^\/api/, '') } },
  },
})
