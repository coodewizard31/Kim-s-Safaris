import test from 'node:test'
import assert from 'node:assert/strict'
import { isAdminPreviewEnvironment, paymentMoney, samplePayments, sampleCustomers } from '../src/lib/adminPreview.js'

test('sample workspace is limited to staging and isolated local fixtures', () => {
  assert.equal(isAdminPreviewEnvironment('kims-safaris-staging-website.onrender.com', 'https://kims-safaris-staging-api.onrender.com'), true)
  assert.equal(isAdminPreviewEnvironment('127.0.0.1', ''), true)
  for (const [host, api] of [['kimsafaris.com', ''], ['www.kimsafaris.com', ''], ['kims-safaris-staging-website.onrender.com', 'https://production.example'], ['localhost', 'https://production.example'], ['kims-safaris-staging-website.onrender.com.attacker.test', 'https://kims-safaris-staging-api.onrender.com']]) {
    assert.equal(isAdminPreviewEnvironment(host, api), false)
  }
})
test('sample identities are fictional and payment formatting rejects missing amounts', () => {
  assert.ok(sampleCustomers.every(customer => customer.email.endsWith('@example.test')))
  assert.ok(samplePayments.every(payment => payment.provider === 'paystack_test'))
  assert.match(paymentMoney('13000.00', 'KES'), /13,000\.00/)
  for (const amount of [null, '', 'invalid', Infinity]) assert.equal(paymentMoney(amount, 'KES'), 'Amount unavailable')
  assert.equal(paymentMoney('13', 'INVALID'), 'Amount unavailable')
})
