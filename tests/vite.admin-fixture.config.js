import { mergeConfig } from 'vite'
import baseConfig from '../vite.config.js'
import { authModule } from './admin-fixture-auth.js'

// Explicit local review configuration only. Never use for deployment builds.
export default mergeConfig(baseConfig, {
  plugins: [{
    name: 'local-admin-auth-fixture',
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        if (request.url?.split('?')[0] !== '/src/lib/supabase.js') return next()
        response.setHeader('Content-Type', 'application/javascript')
        response.end(authModule)
      })
    },
  }],
  server: {
    host: '127.0.0.1', port: 5178, strictPort: true,
    proxy: { '/api': { target: 'http://127.0.0.1:8013' } },
  },
})
