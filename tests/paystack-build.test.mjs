import test from 'node:test'
import assert from 'node:assert/strict'
import { checkRenderBuild } from '../scripts/check-render-build.mjs'

const config = { VITE_API_ORIGIN: 'https://kims-safaris-staging-api.onrender.com',
  PUBLIC_SITE_ORIGIN: 'https://kims-safaris-staging-website.onrender.com',
  VITE_SUPABASE_URL: 'https://example.supabase.co', VITE_SUPABASE_PUBLISHABLE_KEY: 'sb_publishable_fixture',
  VITE_ENABLE_PAYMENT_SANDBOX: 'true', VITE_PAYMENTS_ENVIRONMENT: 'staging' }
test('test checkout builds only for the designated staging frontend and API', () => {
  assert.doesNotThrow(() => checkRenderBuild(config))
  for (const change of [{ PUBLIC_SITE_ORIGIN: 'https://kimsafaris.com' }, { VITE_API_ORIGIN: 'https://kims-safaris-api.onrender.com' }, { VITE_PAYMENTS_ENVIRONMENT: 'production' }]) {
    assert.throws(() => checkRenderBuild({ ...config, ...change }))
  }
})
