import test from 'node:test'
import assert from 'node:assert/strict'
import { checkRenderBuild } from '../scripts/check-render-build.mjs'

const settings = { VITE_API_ORIGIN: 'https://api.example.test', VITE_SUPABASE_URL: 'https://auth.example.test', VITE_SUPABASE_PUBLISHABLE_KEY: 'sb_publishable_fixture' }

test('Render build requires the separate API and public auth configuration', () => {
  checkRenderBuild(settings)
  assert.throws(() => checkRenderBuild({}), /Set the API origin/)
  assert.throws(() => checkRenderBuild({ ...settings, VITE_SUPABASE_PUBLISHABLE_KEY: 'sb_secret_private' }), /secret key/)
  const payload = Buffer.from(JSON.stringify({ role: 'service_role' })).toString('base64url')
  assert.throws(() => checkRenderBuild({ ...settings, VITE_SUPABASE_PUBLISHABLE_KEY: `header.${payload}.signature` }), /publishable key/)
  assert.throws(() => checkRenderBuild({ ...settings, VITE_ENABLE_PAYMENT_SANDBOX: 'true' }), /disabled/)
})
