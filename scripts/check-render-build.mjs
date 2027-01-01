import { apiUrl } from '../src/lib/apiUrl.js'

export function checkRenderBuild(env) {
  if (!env.VITE_API_ORIGIN || !env.VITE_SUPABASE_URL || !env.VITE_SUPABASE_PUBLISHABLE_KEY) {
    throw new Error('Set the API origin, Supabase URL and public publishable key in Render before building.')
  }
  apiUrl('/api/health', env.VITE_API_ORIGIN)
  const auth = new URL(env.VITE_SUPABASE_URL)
  if (auth.protocol !== 'https:' || auth.username || auth.password || auth.origin !== env.VITE_SUPABASE_URL) {
    throw new Error('The Supabase URL must be an HTTPS origin.')
  }
  const key = env.VITE_SUPABASE_PUBLISHABLE_KEY
  if (key.startsWith('sb_secret_')) throw new Error('A secret key must never enter a browser build.')
  if (!key.startsWith('sb_publishable_')) {
    let role
    try { role = JSON.parse(Buffer.from(key.split('.')[1], 'base64url').toString()).role } catch { /* Reject below. */ }
    if (role !== 'anon') throw new Error('Use a Supabase publishable key or legacy anon key for the browser.')
  }
  if (env.VITE_ADMIN_WORKSPACE_ENABLED === 'true' && !(
    env.PUBLIC_SITE_ORIGIN === 'https://kimsafaris.com' &&
    env.VITE_API_ORIGIN === 'https://kims-safaris-api.onrender.com' &&
    env.VITE_ENABLE_PAYMENT_SANDBOX !== 'true'
  )) throw new Error('The production workspace requires the production site and API with payment checkout disabled.')
  if (env.VITE_ENABLE_PAYMENT_SANDBOX === 'true' && !(
    env.VITE_PAYMENTS_ENVIRONMENT === 'staging' &&
    env.PUBLIC_SITE_ORIGIN === 'https://kims-safaris-staging-website.onrender.com' &&
    env.VITE_API_ORIGIN === 'https://kims-safaris-staging-api.onrender.com'
  )) throw new Error('This release keeps payment entry points disabled.')
}

if (import.meta.url === new URL(process.argv[1], 'file:').href) {
  try { checkRenderBuild(process.env) }
  catch (error) { console.error(error.message); process.exitCode = 1 }
}
