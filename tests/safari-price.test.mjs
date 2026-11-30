import test from 'node:test'
import assert from 'node:assert/strict'
import { safariPrice } from '../src/lib/safariPrice.js'

test('booking price context preserves the listed unit without inventing a group total', () => {
  const safari = { price: '100.00', currency: 'KES', pricing_basis: 'per_person' }
  assert.match(safariPrice(safari), /100\.00 per person$/)
  assert.match(safariPrice({ ...safari, pricing_basis: 'per_group' }), /100\.00 per group$/)
  assert.match(safariPrice({ ...safari, pricing_basis: 'per_person_sharing' }), /per person sharing a room$/)
})

test('unusable listed prices fail to confirmation copy rather than a false zero quote', () => {
  for (const price of [null, '', 'invalid', -1, 0]) {
    assert.equal(safariPrice({ price, currency: 'KES' }), 'Price to be confirmed')
  }
  assert.equal(safariPrice({ price: 100, currency: 'invalid' }), 'Price to be confirmed')
})
