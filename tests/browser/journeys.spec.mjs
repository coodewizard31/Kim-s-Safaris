import { test, expect } from '@playwright/test'

test.beforeEach(async ({ context }) => {
  // The browser suite must not contact Supabase, merchants or other remote hosts.
  await context.route('**/*', route => {
    const url = new URL(route.request().url())
    return ['127.0.0.1', 'localhost'].includes(url.hostname) ? route.continue() : route.abort('blockedbyclient')
  })
})

async function signIn(page, identity = 'first-admin') {
  await page.goto('/admin')
  await page.getByLabel('Email address', { exact: true }).fill(`${identity}@example.test`)
  await page.getByLabel('Password', { exact: true }).fill('fixture-password')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  if (identity !== 'outsider' && page.viewportSize().width < 700) await page.getByRole('button', {name:'Open admin menu',exact:true}).click()
}

async function booking(page, name) {
  const loaded = page.waitForResponse(response => response.url().endsWith('/api/safaris/'))
  await page.goto('/')
  expect((await loaded).status()).toBe(200)
  await page.goto('/experience?id=1')
  await page.getByRole('button', { name: 'Request this experience', exact: true }).click()
  await expect(page.getByText('Listed price:', { exact: false })).toBeVisible()
  await page.getByLabel('Name', { exact: true }).fill(name)
  await page.getByLabel('Email', { exact: true }).fill('browser@example.com')
  await page.getByLabel('Phone, including country code for international numbers').fill('+254712345678')
  await page.getByLabel('Travel date, Kenya time').fill('2035-12-10')
  await page.getByLabel('Number of guests').fill('2')
  await page.getByRole('button', { name: 'Review booking request' }).click()
}

async function loseFirstResponse(page, endpoint) {
  const state = { calls: 0, key: null }
  await page.route(`**/api/${endpoint}/`, async route => {
    state.calls++
    const key = route.request().headers()['idempotency-key']
    if (!state.key) state.key = key
    else expect(key).toBe(state.key)
    const response = await route.fetch()
    expect(response.status()).toBe(201)
    if (state.calls === 1) await route.abort('connectionreset')
    else await route.fulfill({ response })
  })
  return state
}

test('lost booking response recovers one reference, then admin manages it', async ({ page }, info) => {
  const name = `Booking ${info.project.name} ${Date.now()}`
  await booking(page, name)
  const state = await loseFirstResponse(page, 'bookings')
  await page.getByRole('button', { name: 'Send booking request' }).click()
  await expect(page.getByRole('alert')).toContainText('Receipt is uncertain')
  await page.getByRole('button', { name: 'Send booking request' }).click()
  await expect(page.getByRole('heading', { name: 'Request received' })).toBeFocused()
  const confirmation = await page.locator('.customer-form [role="status"]').innerText()
  await page.screenshot({ path: info.outputPath('booking-confirmation.png') })
  const id = confirmation.match(/Booking #(\d+)/)[1]
  expect(state.calls).toBe(2)
  await expect(page.getByText('This page does not send a confirmation email.')).toBeVisible()
  await signIn(page)
  await page.getByRole('button', { name: 'Bookings & enquiries', exact: true }).click()
  await page.getByRole('searchbox').fill(name)
  await expect(page.locator('.request-queue-item')).toHaveCount(1)
  await page.getByRole('button', { name: `View booking #${id}`, exact: true }).click()
  await expect(page.locator('#booking-detail-title')).toBeFocused()
  await page.getByLabel('New status', { exact: true }).selectOption('confirmed')
  await page.getByRole('button', { name: 'Review status change' }).click()
  await page.getByRole('button', { name: 'Confirm change', exact: true }).click()
  await expect(page.getByText(`Booking #${id} saved as Confirmed.`)).toBeVisible()
  await expect(page.locator('.admin-audit')).toContainText('first-admin')
  await page.getByRole('button', { name: 'Refresh records' }).click()
  await expect(page.locator('#booking-detail-title')).toBeFocused()
  await expect(page.locator('.admin-record-detail')).toContainText('browser@example.com')
  await page.screenshot({ path: info.outputPath('admin-booking.png') })
  await page.getByRole('button', { name: 'Close details' }).click()
  await expect(page.getByRole('button', { name: `View booking #${id}`, exact: true })).toBeFocused()
})

test('changed details after uncertain receipt never create another request', async ({ page }, info) => {
  const original = `Uncertain ${info.project.name} ${Date.now()}`
  await booking(page, original)
  const state = await loseFirstResponse(page, 'bookings')
  await page.getByRole('button', { name: 'Send booking request' }).click()
  await expect(page.getByRole('alert')).toContainText('Receipt is uncertain')
  await page.getByRole('button', { name: 'Edit details', exact: true }).click()
  await expect(page.getByLabel('Name', { exact: true })).toHaveValue(original)
  await page.getByLabel('Name', { exact: true }).fill(`${original} Changed`)
  await page.getByRole('button', { name: 'Review booking request' }).click()
  await page.getByRole('button', { name: 'Send booking request' }).click()
  await expect(page.getByRole('alert')).toContainText('before sending changed details')
  expect(state.calls).toBe(1)
  await expect(page.getByRole('alert').getByRole('link', { name: 'Contact Kim' })).toHaveAttribute('href', '/contact')
})

test('vehicle enquiry survives a lost response and retains admin follow-up details', async ({ page }, info) => {
  const name = `Vehicle ${info.project.name} ${Date.now()}`
  await page.goto('/transport')
  await page.getByLabel('Preferred vehicle', { exact: true }).selectOption('toyota-noah')
  await page.getByLabel('Pickup location', { exact: true }).fill('Malindi airport')
  await page.getByLabel('Destination', { exact: true }).fill('Watamu hotel')
  await page.getByLabel('Pickup date and time', { exact: true }).fill('2035-12-11T10:30')
  await page.getByLabel('Number of passengers').fill('4')
  await page.getByLabel('Your name').fill(name)
  await page.getByLabel('Phone number', { exact: true }).fill('+254712345678')
  await page.getByLabel('Journey details, optional').fill('Four bags and a return transfer.')
  await page.getByRole('button', { name: 'Review transport enquiry' }).click()
  await page.getByRole('button', { name: 'Edit journey details' }).click()
  await expect(page.getByLabel('Preferred vehicle', { exact: true })).toBeFocused()
  await page.getByRole('button', { name: 'Review transport enquiry' }).click()
  const state = await loseFirstResponse(page, 'vehicle-enquiries')
  await page.getByRole('button', { name: 'Send transport enquiry' }).click()
  await expect(page.getByRole('alert')).toContainText('Receipt is uncertain')
  await page.getByRole('button', { name: 'Send transport enquiry' }).click()
  await expect(page.getByRole('heading', { name: 'Enquiry received', exact: true })).toBeVisible()
  expect(state.calls).toBe(2)
  await signIn(page, 'second-admin')
  await page.getByRole('button', { name: 'Fleet & Transfers', exact: true }).click()
  await page.getByRole('searchbox').fill(name)
  await expect(page.locator('.request-queue-item')).toHaveCount(1)
  await page.getByRole('button', { name: /^View enquiry #/ }).click()
  for (const value of ['Malindi airport', 'Watamu hotel', '10:30 EAT', 'Four bags and a return transfer.']) {
    await expect(page.locator('.admin-record-detail')).toContainText(value)
  }
  await page.getByLabel('New status', { exact: true }).selectOption('contacted')
  await page.getByRole('button', { name: 'Review status change' }).click()
  await page.getByRole('button', { name: 'Confirm change', exact: true }).click()
  await expect(page.locator('.admin-audit')).toContainText('second-admin')
})

test('outsiders and anonymous users cannot read admin records, payments stay disabled', async ({ page, request }) => {
  await signIn(page, 'outsider')
  await expect(page.getByRole('alert')).toContainText('does not have administrator access')
  expect((await request.get('/api/admin/bookings')).status()).toBe(401)
  expect((await request.get('/api/payments/records')).status()).toBe(401)
  const methods = await (await request.get('/api/payments/methods')).json()
  expect(methods.payment_methods.every(method => !method.enabled)).toBe(true)
})

test('server errors recover and keyboard close restores the booking trigger', async ({ page }) => {
  await page.route('**/api/safaris/', route => route.fulfill({ status: 503, json: {} }))
  await page.goto('/')
  await expect(page.locator('#experiences').getByRole('alert')).toContainText('Unable to load experiences')
  await page.unroute('**/api/safaris/')
  await page.getByRole('button', { name: 'Retry experiences' }).click()
  await page.goto('/experience?id=1')
  await page.getByRole('button', { name: 'Request this experience', exact: true }).press('Enter')
  await expect(page.locator('#booking-request-title')).toBeFocused()
  await page.getByRole('button', { name: 'Close request' }).press('Enter')
  await expect(page.getByRole('button', { name: 'Request this experience', exact: true })).toBeFocused()
})

test('public routes, images and themes fit the viewport', async ({ page }) => {
  for (const path of ['/', '/transport', '/contact']) {
    expect((await page.goto(path)).status()).toBe(200)
    for (const theme of ['light', 'dark']) {
      const button = page.getByRole('button', { name: 'Dark mode', exact: true })
      if ((await button.getAttribute('aria-pressed') === 'true') !== (theme === 'dark')) await button.click()
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    }
    expect(await page.evaluate(async () => {
      await document.fonts.ready
      return document.fonts.check('400 16px Poppins') && document.fonts.check('600 32px "Playfair Display"')
    })).toBe(true)
  }
  await page.goto('/transport')
  const images = page.locator('img.vehicle-photo')
  for (const image of await images.all()) {
    await image.scrollIntoViewIfNeeded()
    await expect.poll(() => image.evaluate(node => node.complete && node.naturalWidth > 0)).toBe(true)
  }
})

test('request history recovers independently and status review never saves before confirmation', async ({ page }, info) => {
  await signIn(page)
  await page.getByRole('button', { name: 'Bookings & enquiries', exact: true }).click()
  await page.getByRole('searchbox').fill('#1')
  await page.route('**/api/admin/bookings/1/history', route => route.fulfill({ status: 503, json: { detail: 'History temporarily unavailable' } }))
  await page.getByRole('button', { name: 'View booking #1', exact: true }).click()
  await expect(page.locator('.admin-audit').getByRole('alert')).toBeVisible()
  await page.unroute('**/api/admin/bookings/1/history')
  await page.getByRole('button', { name: 'Refresh history' }).click()
  await expect(page.locator('.admin-audit').getByRole('alert')).toHaveCount(0)
  const original = await page.getByLabel('New status', { exact: true }).inputValue()
  await expect(page.getByRole('button', { name: 'Review status change' })).toBeDisabled()
  const next = original === 'confirmed' ? 'pending' : 'confirmed'
  let writes = 0
  await page.route('**/api/admin/bookings/1/status', route => { writes++; return route.continue() })
  await page.getByLabel('New status', { exact: true }).selectOption(next)
  await page.getByRole('button', { name: 'Review status change' }).click()
  await page.getByRole('button', { name: 'Keep current status' }).click()
  expect(writes).toBe(0)
  await page.getByRole('button', { name: 'Review status change' }).click()
  await page.getByRole('button', { name: 'Confirm change', exact: true }).click()
  await expect(page.getByText(`Booking #1 saved as ${next === 'pending' ? 'Pending' : 'Confirmed'}.`)).toBeVisible()
  expect(writes).toBe(1)
  await expect(page.locator('.admin-audit li').first()).toContainText('first-admin')
  await expect(page.locator('.admin-audit li').first().locator('time')).toContainText('EAT')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.screenshot({ path: info.outputPath('request-review-history.png'), fullPage: true })
})

test('vehicle illustrations load and choosing a card fills the transfer form', async ({ page }) => {
  await page.goto('/transport')
  await expect(page.getByRole('heading', { name: 'Transfers & Vehicle Hire', exact: true })).toBeVisible()
  const fleet = page.getByRole('region', { name: 'Choose a vehicle' })
  for (const name of ['Toyota Aqua', 'Toyota Wish', 'Toyota Noah', 'passenger coach']) {
    const image = fleet.getByRole('img', { name: `Illustration of a ${name}` })
    await image.scrollIntoViewIfNeeded()
    await expect.poll(() => image.evaluate(node => node.complete && node.naturalWidth > 0)).toBe(true)
  }
  const selector = page.getByLabel('Preferred vehicle', { exact: true })
  const noah = fleet.getByRole('button', { name: 'Choose Toyota Noah', exact: true })
  await noah.click()
  await expect(selector).toHaveValue('toyota-noah')
  await expect(selector).toBeFocused()
  await expect(noah).toHaveAttribute('aria-pressed', 'true')
  await selector.selectOption('toyota-wish')
  await expect(noah).toHaveAttribute('aria-pressed', 'false')
  await expect(fleet.getByRole('button', { name: 'Choose Toyota Wish', exact: true })).toHaveAttribute('aria-pressed', 'true')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
