import { test, expect } from '@playwright/test'

test.beforeEach(async ({ context }) => {
  await context.route('**/*', route => ['127.0.0.1', 'localhost'].includes(new URL(route.request().url()).hostname) ? route.continue() : route.abort())
})

test('customer reviews calculated amount before opening test checkout', async ({ page }) => {
  test.skip(!test.info().config.configFile.endsWith('playwright.paystack.config.mjs'), 'Separate payment fixture build required')
  let payload
  const saved = { booking_id: 21, amount: '251.00', currency: 'KES', status: 'pending', booking_status: 'pending', access_token: 'synthetic-private-token' }
  await page.route('**/api/payments/bookings', route => {
    payload = route.request().postDataJSON()
    return route.fulfill({ json: saved, status: 201 })
  })
  await page.route('**/api/payments/checkout', route => route.fulfill({ json: { ...saved, checkout_url: 'https://checkout.paystack.com/synthetic' } }))
  await page.goto('/')
  await page.getByRole('button', { name: 'Book and pay (test)' }).click()
  const form = page.getByRole('region', { name: 'Sandbox booking and checkout' })
  await form.getByLabel('Name', { exact: true }).fill('Synthetic Customer')
  await form.getByLabel('Email', { exact: true }).fill('synthetic@example.test')
  await form.getByLabel('Phone', { exact: true }).fill('0700000000')
  await form.getByLabel('Travel date', { exact: true }).fill('2035-12-10')
  await form.getByLabel('Guests', { exact: true }).fill('2')
  await form.getByRole('button', { name: 'Save booking and show total' }).click()
  await expect(form.getByRole('status')).toContainText('KES 251.00')
  expect(payload.number_of_guests).toBe(2)
  expect(payload).not.toHaveProperty('amount')
  await form.getByRole('button', { name: 'Accept total and prepare test checkout' }).click()
  await expect(form.getByRole('link', { name: 'Open M-Pesa or card checkout' })).toHaveAttribute('href', 'https://checkout.paystack.com/synthetic')
  await expect(form.getByRole('link', { name: 'Open M-Pesa or card checkout' })).not.toHaveAttribute('target', '_blank')
})

test('private quote strips URL token and shows agreed scope before payment', async ({ page }) => {
  test.skip(!test.info().config.configFile.endsWith('playwright.paystack.config.mjs'), 'Separate payment fixture build required')
  let auth
  await page.route('**/api/payments/quote', route => {
    auth = route.request().headers().authorization
    return route.fulfill({ json: { booking_id: 22, amount: '7000.00', currency: 'KES', status: 'pending', booking_status: 'pending', description: 'Synthetic itinerary with transport and entry.' } })
  })
  await page.goto('/payment#access=synthetic-quote-access')
  await expect(page.getByText('Synthetic itinerary with transport and entry.')).toBeVisible()
  await expect(page.getByRole('status')).toContainText('KES 7000.00')
  await expect(page).toHaveURL(/\/payment$/)
  expect(auth).toBe('Bearer synthetic-quote-access')
})
