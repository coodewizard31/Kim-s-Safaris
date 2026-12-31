import { test, expect } from '@playwright/test'
const published = [
  { id: 101, name: 'Gedi Ruins', description: 'Coastal heritage under the forest canopy.', departure_location: 'Watamu', category: 'coastal_experience', price: '5500', currency: 'KES', pricing_basis: 'per_person' },
  { id: 102, name: 'Mida Creek', description: 'Mangrove channels.', departure_location: 'Watamu', category: 'coastal_experience', price: '5000', currency: 'KES', pricing_basis: 'per_person' },
  { id: 103, name: 'Unpriced trip', description: 'Awaiting a price.', category: 'wildlife_safari', price: null, currency: 'KES', pricing_basis: 'per_person' },
]
test.beforeEach(async ({ page }) => {
  await page.route('**/api/safaris/', route => route.fulfill({ json: { safaris: published } }))
})
test('catalogue filters, price sorting and empty state preserve API managed pricing', async ({ page }) => {
  await page.goto('/experiences')
  await expect(page.getByRole('heading', {name:'Coastal experiences',exact:true})).toBeVisible()
  await expect(page.locator('.safari-card')).toHaveCount(3)
  await page.getByRole('combobox', {name:'Sort by price',exact:true}).selectOption('low')
  await expect(page.locator('.safari-card').first()).toContainText('Mida Creek')
  await expect(page.locator('.safari-card').last()).toContainText('Price to be confirmed')
  await page.getByLabel('Search experiences').fill('not a real trip')
  await expect(page.getByRole('heading',{name:'No matching experiences'})).toBeVisible()
  await page.getByRole('button',{name:'Reset filters'}).click()
  await expect(page.locator('.safari-card')).toHaveCount(3)
  await expect(page.getByRole('button',{name:'Book and pay (test)'})).toHaveCount(0)
  expect(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})
test('direct detail link uses published inventory and opens existing booking flow', async ({ page }) => {
  await page.goto('/experience?id=101')
  await expect(page.getByRole('heading',{name:'Gedi Ruins',exact:true})).toBeVisible()
  await page.getByRole('button',{name:'Request this experience',exact:true}).click()
  await expect(page.getByRole('heading',{name:'Request Gedi Ruins'})).toBeFocused()
  await page.getByRole('button',{name:'Close request'}).click()
  await expect(page.getByRole('button',{name:'Request this experience',exact:true})).toBeFocused()
  await page.goto('/experience?id=999')
  await expect(page.getByText('This experience is unavailable.',{exact:true})).toBeVisible()
})
test('failed catalogue load has recovery without false empty inventory', async ({ page }) => {
  await page.route('**/api/safaris/', route=>route.fulfill({status:503,json:{}}))
  await page.goto('/experiences')
  await expect(page.getByRole('alert')).toContainText('Unable to load experiences')
  await page.route('**/api/safaris/', route=>route.fulfill({json:{safaris:published}}))
  await page.getByRole('button',{name:'Retry experiences'}).click()
  await expect(page.locator('.safari-card')).toHaveCount(3)
})
test('exported imagery loads on hero, catalogue and detail without layout overflow', async ({page},info) => {
  await page.goto('/')
  const hero=page.locator('.coast-hero-photo img')
  await expect.poll(()=>hero.evaluate(img=>img.complete && img.naturalWidth>0)).toBe(true)
  for(const img of await page.locator('img').all()){ await img.scrollIntoViewIfNeeded(); await expect.poll(()=>img.evaluate(el=>el.complete && el.naturalWidth>0)).toBe(true) }
  await page.evaluate(()=>scrollTo(0,0))
  await page.screenshot({path:`/Users/cate/Documents/Codex/2026-11-05/referenced-chatgpt-conversation-this-is-an/work/redesign/with-stitch-images-${info.project.name}.png`,fullPage:true})
  await page.goto('/experiences')
  const photo=page.locator('.safari-card').first().locator('img')
  await photo.scrollIntoViewIfNeeded()
  await expect.poll(()=>photo.evaluate(img=>img.complete && img.naturalWidth>0)).toBe(true)
  await expect(photo).toHaveAttribute('src','/images/coastal/gedi-ruins.jpg')
  await page.goto('/experience?id=101')
  await expect.poll(()=>page.locator('.coast-detail-photo').evaluate(img=>img.complete && img.naturalWidth>0)).toBe(true)
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
})
test('homepage shows the real request form directly and finder preserves chosen interest', async ({page},info)=>{
  await page.goto('/')
  const form=page.locator('#enquiry .customer-form')
  await expect(form.getByRole('textbox',{name:'Name',exact:true})).toBeVisible()
  await expect(form.getByLabel('Number of guests')).toHaveAttribute('min','2')
  await expect(form.getByLabel('Email',{exact:true})).toHaveAttribute('required','')
  await expect(form.getByLabel('Phone, including country code for international numbers')).toHaveAttribute('required','')
  await form.getByRole('combobox',{name:'Experience',exact:true}).selectOption('101')
  await expect(form.getByRole('heading',{name:'Request Gedi Ruins'})).toBeVisible()
  await expect(form).toContainText('5,500')
  if(info.project.name==='mobile'){
    await page.getByRole('button',{name:'Menu',exact:true}).click()
    await expect(page.getByRole('navigation',{name:'Main navigation'})).toBeVisible()
  }
  await page.locator('.home-finder').getByLabel('What sounds like your day?').selectOption('heritage')
  await page.getByRole('button',{name:'Find my day out'}).click()
  await expect(page).toHaveURL(/interest=heritage/)
  await expect(page.locator('.safari-card')).toHaveCount(1)
  await expect(page.locator('.safari-card')).toContainText('Gedi Ruins')
})
