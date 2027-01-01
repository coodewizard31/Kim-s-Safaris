// Preview access changes presentation only. Real admin data still requires API authentication.
export function isAdminPreviewEnvironment(hostname, apiOrigin) {
  return (hostname === 'kims-safaris-staging-website.onrender.com' && apiOrigin === 'https://kims-safaris-staging-api.onrender.com') ||
    (['localhost', '127.0.0.1'].includes(hostname) && !apiOrigin)
}
export function isSavedWorkspaceEnabled(hostname, apiOrigin, productionEnabled) {
  return isAdminPreviewEnvironment(hostname, apiOrigin) ||
    (productionEnabled !== 'false' &&
      ['kimsafaris.com', 'www.kimsafaris.com', 'kims-safaris-website.onrender.com'].includes(hostname) &&
      apiOrigin === 'https://kims-safaris-api.onrender.com')
}
export const samplePayments = [
  { id: 901, booking_id: 701, provider: 'paystack_test', payment_method: 'card', amount: '13000.00', currency: 'KES', status: 'paid', transaction_reference: 'sample-paystack-card-901-not-a-real-transaction', created_at: '2027-01-01T08:20:00Z' },
  { id: 902, booking_id: 702, provider: 'paystack_test', payment_method: 'mobile_money', amount: '10000.00', currency: 'KES', status: 'pending', transaction_reference: null, created_at: '2027-01-01T08:30:00Z' },
  { id: 903, booking_id: 703, provider: 'paystack_test', payment_method: 'card', amount: '11000.00', currency: 'KES', status: 'failed', transaction_reference: 'sample-declined-903', created_at: '2027-01-01T08:40:00Z' },
  { id: 904, booking_id: 704, provider: 'paystack_test', payment_method: 'hosted_checkout', amount: '6000.00', currency: 'KES', status: 'cancelled', transaction_reference: 'sample-cancelled-904', created_at: '2027-01-01T08:50:00Z' },
]
export const sampleCustomers = [
  { id: 'guest-a', name: 'Sample guest A', email: 'guest-a@example.test', phone: '+254 700 000 001', requests: [
    { id: 'BK-701', type: 'Safari booking', title: 'Marafa / Hell’s Kitchen', date: '12 Jan 2027', status: 'Confirmed' },
    { id: 'TR-801', type: 'Transfer enquiry', title: 'Malindi → Watamu', date: '11 Jan 2027', status: 'Contacted' },
  ] },
  { id: 'guest-b', name: 'Sample guest B', email: 'guest-b@example.test', phone: '+254 700 000 002', requests: [
    { id: 'BK-702', type: 'Safari booking', title: 'Mida Creek', date: '14 Jan 2027', status: 'Pending' },
  ] },
  { id: 'guest-c', name: 'Sample guest C', email: 'guest-c@example.test', phone: '+254 700 000 003', requests: [
    { id: 'BK-703', type: 'Safari booking', title: 'Gedi Ruins', date: '15 Jan 2027', status: 'Pending' },
  ] },
]
export function paymentMoney(amount, currency) {
  if (!['string', 'number'].includes(typeof amount) || (typeof amount === 'string' && !amount.trim()) || !Number.isFinite(Number(amount)) || !/^[A-Z]{3}$/.test(currency || '')) return 'Amount unavailable'
  try { return new Intl.NumberFormat('en-KE', { style: 'currency', currency, currencyDisplay: 'code' }).format(Number(amount)) }
  catch { return 'Amount unavailable' }
}
