import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'

test('built public pages have exact-domain metadata and private pages stay unindexed', async ({ request }) => {
  for (const path of ['/', '/transport', '/contact']) {
    const response = await request.get(path)
    expect(response.status()).toBe(200)
    expect(await response.text()).toContain(`rel="canonical" href="https://kimsafaris.com${path === '/' ? '/' : path}"`)
  }
  const admin = await request.get('/admin')
  expect(admin.status()).toBe(200)
  expect(await admin.text()).toContain('noindex,nofollow')
  expect(await admin.text()).not.toContain('rel="canonical"')
  const sitemap = await (await request.get('/sitemap.xml')).text()
  expect(sitemap).toContain('https://kimsafaris.com/transport')
  expect(sitemap).not.toContain('/admin')
  expect(sitemap).not.toContain('/api/')
  expect((await request.get('/missing-page')).status()).toBe(404)
  expect((await request.get('/assets/missing.js')).status()).toBe(404)
})

test('fixture survives overlapping admin reads using separate SQLite connections', async ({ request }) => {
  const responses = await Promise.all(Array.from({ length: 40 }, (_, i) => request.get(
    ['/api/safaris/', '/api/admin/bookings', '/api/admin/overview', '/api/admin/vehicle-enquiries'][i % 4],
    { headers: { Authorization: 'Bearer first-admin' } },
  )))
  for (const response of responses) expect(response.status()).toBe(200)
})

test('simultaneous ordinary submissions save one row and conflicting replays fail', async ({ request }) => {
  for (const endpoint of ['bookings', 'vehicle-enquiries']) {
    const key = randomUUID()
    const name = `HTTP ${endpoint} ${key}`
    const payload = endpoint === 'bookings'
      ? { customer_name: name, email: 'browser@example.com', phone: '+254712345678', safari_package_id: 1, travel_date: '2035-12-10', number_of_guests: 2 }
      : { customer_name: name, phone: '+254712345678', vehicle: 'toyota-noah', pickup_location: 'Airport', destination: 'Hotel', pickup_datetime: '2035-12-10T10:30:00+03:00', passengers: 4 }
    const options = { data: payload, headers: { 'Idempotency-Key': key } }
    const responses = await Promise.all(Array.from({ length: 6 }, () => request.post(`/api/${endpoint}/`, options)))
    const bodies = await Promise.all(responses.map(async response => {
      expect(response.status()).toBe(201)
      expect(response.headers()['cache-control']).toBe('no-store')
      return response.json()
    }))
    for (const body of bodies) expect(body).toEqual(bodies[0])
    const conflict = await request.post(`/api/${endpoint}/`, { ...options, data: { ...payload, customer_name: 'Changed' } })
    expect(conflict.status()).toBe(409)
    const saved = await (await request.get(`/api/admin/${endpoint}`, { headers: { Authorization: 'Bearer first-admin' } })).json()
    expect((saved.bookings || saved.enquiries).filter(row => row.customer_name === name)).toHaveLength(1)
  }
})

test('oversized customer requests fail privately and payment methods stay disabled', async ({ request }) => {
  for (const path of ['bookings', 'vehicle-enquiries']) {
    const response = await request.post(`/api/${path}/`, { data: 'x'.repeat(17000), headers: { 'Content-Type': 'application/json' } })
    expect(response.status()).toBe(413)
    expect(response.headers()['cache-control']).toBe('no-store')
    expect((await request.get(`/api/${path}/`)).status()).toBe(405)
  }
  const methods = await (await request.get('/api/payments/methods')).json()
  expect(methods.payment_methods.every(method => !method.enabled)).toBe(true)
  expect((await request.get('/api/admin/bookings')).status()).toBe(401)
  expect((await request.get('/api/payments/records')).status()).toBe(401)
})
