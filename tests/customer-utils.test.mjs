import test from 'node:test'
import assert from 'node:assert/strict'
import { kenyaDate, enquiryPayload, customerRequest } from '../src/lib/customerRequest.js'
import { matchesRecord } from '../src/lib/adminRecords.js'

test('Kenya date crosses UTC midnight correctly and pickup always carries EAT', () => {
  assert.equal(kenyaDate(new Date('2030-01-01T22:00:00Z')), '2030-01-02')
  const form = new Map([['passengers', '4'], ['pickup_datetime', '2030-01-02T10:30']])
  assert.deepEqual(enquiryPayload(form), { passengers: 4, pickup_datetime: '2030-01-02T10:30:00+03:00' })
})
test('admin searches journey destination and pickup', () => {
  assert.equal(matchesRecord({ destination: 'Naivasha', pickup_location: 'JKIA' }, 'naivasha', ''), true)
  assert.equal(matchesRecord({ pickup_location: 'JKIA' }, 'jkia', ''), true)
})
test('customer requests accept a pending reference and never contact payment endpoints', async () => {
  const previous = global.fetch
  try {
    global.fetch = async (url, options) => {
      assert.equal(url, '/api/bookings/')
      assert.equal(options.method, 'POST')
      return new Response(JSON.stringify({ booking_id: 12, status: 'pending' }), { status: 201 })
    }
    assert.equal((await customerRequest('bookings', { customer_name: 'Customer' }, 'booking_id')).booking_id, 12)
  } finally { global.fetch = previous }
})
test('ambiguous responses discourage duplicate submissions and never echo raw server data', async () => {
  const previous = global.fetch
  try {
    for (const response of [new Response('private HTML', { status: 502 }), new Response('{}', { status: 201 }), new Response('{"detail":"private"}', { status: 500 })]) {
      global.fetch = async () => response
      await assert.rejects(customerRequest('bookings', {}, 'booking_id'), /Contact Kim before submitting again/)
    }
    global.fetch = async () => { throw new TypeError('network') }
    await assert.rejects(customerRequest('bookings', {}, 'booking_id'), /avoid a duplicate/)
    global.fetch = async () => new Response('{}', { status: 422 })
    await assert.rejects(customerRequest('bookings', {}, 'booking_id'), /Check your details/)
  } finally { global.fetch = previous }
})

test('enquiry validation identifies journey fields without exposing submitted values', async () => {
  const previous = global.fetch
  try {
    global.fetch = async () => new Response(JSON.stringify({ detail: [
      { loc: ['body', 'pickup_location'], input: 'private pickup' },
      { loc: ['body', 'destination'], input: 'private destination' },
    ] }), { status: 422 })
    await assert.rejects(customerRequest('vehicle-enquiries', {}, 'enquiry_id'), (error) => {
      assert.match(error.message, /pickup location, destination/)
      assert.doesNotMatch(error.message, /private/)
      return true
    })
  } finally { global.fetch = previous }
})
