import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { test } from 'node:test'
import { matchesRecord } from '../src/lib/adminRecords.js'
import { kenyaTime, travelDate } from '../src/lib/adminFormat.js'

const source = (await readFile(new URL('../src/lib/adminRequest.js', import.meta.url), 'utf8'))
  .replace("import { supabase } from './supabase.js'", 'const supabase = { auth: { getSession: () => globalThis.adminTestSession() } }')
  .replace("'./apiUrl.js'", JSON.stringify(new URL('../src/lib/apiUrl.js', import.meta.url).href))
const { default: adminRequest } = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`)
const originalFetch = globalThis.fetch

function reset(t) {
  globalThis.adminTestSession = async () => ({ data: { session: { access_token: 'fresh-token' } }, error: null })
  t.after(() => { globalThis.fetch = originalFetch; delete globalThis.adminTestSession })
}

test('search supports exact #ID, case-insensitive contacts and combined status filters', () => {
  const record = { id: 12, customer_name: 'Jane Doe', email: 'Jane@Example.com', phone: '0712345678', status: 'pending' }
  assert.equal(matchesRecord(record, '#12', ''), true)
  assert.equal(matchesRecord(record, '#1', ''), false)
  assert.equal(matchesRecord(record, ' JANE@EXAMPLE ', 'pending'), true)
  assert.equal(matchesRecord(record, '071234', ''), true)
  assert.equal(matchesRecord(record, 'jane', 'confirmed'), false)
  assert.equal(matchesRecord({ id: 1, status: 'pending', email: null }, '', ''), true)
})

test('pickup instants display in EAT regardless of source offset, travel dates remain dates', () => {
  assert.equal(kenyaTime('2030-01-01T07:30:00Z'), '01 Jan 2030, 10:30 EAT')
  assert.equal(kenyaTime('2030-01-01T10:30:00+03:00'), '01 Jan 2030, 10:30 EAT')
  assert.equal(travelDate('2030-01-01'), '01 Jan 2030')
})

test('request preserves method/body/signal/custom headers and uses the current session bearer', async (t) => {
  reset(t)
  const signal = new AbortController().signal
  globalThis.fetch = async (path, options) => {
    assert.equal(path, '/api/admin/bookings/1/status')
    assert.equal(options.method, 'PATCH')
    assert.equal(options.body, '{"status":"confirmed"}')
    assert.equal(options.signal, signal)
    assert.equal(options.headers['Content-Type'], 'application/json')
    assert.equal(options.headers['X-Request-ID'], 'test')
    assert.equal(options.headers.Authorization, 'Bearer fresh-token')
    return new Response('{"saved":true}', { status: 200 })
  }
  assert.deepEqual(await adminRequest('/api/admin/bookings/1/status', {
    method: 'PATCH', body: '{"status":"confirmed"}', signal,
    headers: { 'X-Request-ID': 'test', Authorization: 'untrusted' },
  }), { saved: true })
})

test('missing and errored sessions reject before any customer-data request', async (t) => {
  reset(t)
  globalThis.fetch = () => { throw new Error('Network must not be called') }
  for (const result of [{ data: { session: null }, error: null }, { data: { session: null }, error: { message: 'expired' } }]) {
    globalThis.adminTestSession = async () => result
    await assert.rejects(adminRequest('/api/admin/bookings'), /session has expired/)
  }
})

test('API string errors and validation details retain original messages', async (t) => {
  reset(t)
  globalThis.fetch = async () => new Response('{"detail":"Administrator access denied."}', { status: 403 })
  await assert.rejects(adminRequest('/api/admin/bookings'), /Administrator access denied/)
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: [{ loc: ['body', 'status'], msg: 'Invalid status' }] }), { status: 422 })
  await assert.rejects(adminRequest('/api/admin/bookings'), /status: Invalid status/)
})

test('non-JSON errors receive the generic message and interrupted requests propagate', async (t) => {
  reset(t)
  globalThis.fetch = async () => new Response('unavailable', { status: 500 })
  await assert.rejects(adminRequest('/api/admin/bookings'), /Unable to complete the request/)
  globalThis.fetch = async () => { throw new TypeError('Failed to fetch') }
  await assert.rejects(adminRequest('/api/admin/bookings'), /Failed to fetch/)
})
