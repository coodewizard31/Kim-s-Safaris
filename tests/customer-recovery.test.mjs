import test from 'node:test'
import assert from 'node:assert/strict'
import { customerRequest } from '../src/lib/customerRequest.js'

test('lost responses and 409s remain uncertain, validation failures permit correction', async (t) => {
  const original = global.fetch
  t.after(() => { global.fetch = original })
  for (const status of [409, 500, 503]) {
    global.fetch = async () => new Response('{}', { status })
    await assert.rejects(customerRequest('bookings', {}, 'booking_id', 'key'), error => error.receiptUncertain === true)
  }
  global.fetch = async () => { throw new TypeError('network') }
  await assert.rejects(customerRequest('bookings', {}, 'booking_id', 'key'), error => error.receiptUncertain === true)
  for (const status of [400, 404, 422]) {
    global.fetch = async () => new Response('{}', { status })
    await assert.rejects(customerRequest('bookings', {}, 'booking_id', 'key'), error => !error.receiptUncertain)
  }
})
