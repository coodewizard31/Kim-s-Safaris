import test from 'node:test'
import assert from 'node:assert/strict'
import { apiUrl } from '../src/lib/apiUrl.js'

test('local API proxy and separate Render API preserve endpoint paths', () => {
  assert.equal(apiUrl('/api/bookings/', ''), '/api/bookings/')
  assert.equal(apiUrl('/api/admin/bookings/1/status', 'https://api.example.test'), 'https://api.example.test/admin/bookings/1/status')
})

test('API configuration cannot turn authenticated paths into an arbitrary URL', () => {
  assert.throws(() => apiUrl('https://untrusted.test', ''))
  for (const origin of ['http://api.example.test', 'https://user:secret@api.example.test', 'https://api.example.test/path', 'https://api.example.test?x=1', 'https://api.example.test/']) {
    assert.throws(() => apiUrl('/api/admin/me', origin))
  }
})
