import { useEffect, useState } from 'react'
import { apiUrl } from './lib/apiUrl.js'
import './PaymentCheckout.css'

const storageKey = 'kims-paystack-test-checkout'

export default function PaymentCheckout({ safari, onClose }) {
  const [quoteToken] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get('access'))
  const [saved, setSaved] = useState(() => {
    if (quoteToken) return null
    try { return JSON.parse(sessionStorage.getItem(storageKey)) } catch { return null }
  })
  const [idempotencyKey, setIdempotencyKey] = useState(() => {
    try { return sessionStorage.getItem(`${storageKey}-attempt`) || crypto.randomUUID() } catch { return crypto.randomUUID() }
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!quoteToken) return
    window.history.replaceState(null, '', window.location.pathname)
    const controller = new AbortController()
    fetch(apiUrl('/api/payments/quote'), { headers: { Authorization: `Bearer ${quoteToken}` }, signal: controller.signal })
      .then(async (response) => {
        const data = await response.json()
        if (!response.ok) throw new Error(data.detail || 'Unable to retrieve quotation')
        const next = { ...data, access_token: quoteToken }
        setSaved(next)
        try { sessionStorage.setItem(storageKey, JSON.stringify(next)) } catch { /* Memory fallback. */ }
      }).catch((err) => { if (err.name !== 'AbortError') setError(err.message) })
    return () => controller.abort()
  }, [quoteToken])

  async function request(path, options = {}) {
    const response = await fetch(apiUrl(`/api/payments/${path}`), options)
    const data = await response.json()
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Check your booking details and try again.')
    return data
  }
  function remember(data) {
    setSaved(data)
    try { sessionStorage.setItem(storageKey, JSON.stringify(data)) } catch { /* Keep access in memory when browser storage is blocked. */ }
  }
  async function create(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const fields = Object.fromEntries(new FormData(event.currentTarget))
    try {
      try { sessionStorage.setItem(`${storageKey}-attempt`, idempotencyKey) } catch { /* Keep retry identity in memory. */ }
      remember(await request('bookings', { method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey },
        body: JSON.stringify({ ...fields, safari_package_id: safari.id, number_of_guests: Number(fields.number_of_guests) }) }))
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  async function update(action) {
    setBusy(true)
    setError('')
    try {
      const data = await request(action, { method: 'POST', headers: { Authorization: `Bearer ${saved.access_token}` } })
      remember({ ...saved, ...data, access_token: saved.access_token })
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <section className="payment-checkout" aria-label="Sandbox booking and checkout">
    <h3>{safari ? `Book ${safari.name}` : 'Review your payment request'}</h3>
    <p>Paystack test checkout. Use test payment details only. After payment, Kim coordinates pickup and final arrangements.</p>
    {error && <p role="alert">{error}</p>}
    {saved ? <>
      <p role="status">Booking #{saved.booking_id}. Total: {saved.currency} {saved.amount}. Booking: {saved.booking_status}. Payment: {saved.status}.</p>
      {saved.description && <p>{saved.description}</p>}
      {saved.status === 'paid' && <p>Test payment received. Kim’s Safaris will confirm pickup details and final arrangements.</p>}
      <p>Payment confirmation comes from the provider. Returning here does not confirm payment.</p>
      <button disabled={busy || saved.status === 'paid'} onClick={() => update('checkout')}>Accept total and prepare test checkout</button>
      {saved.checkout_url && saved.status !== 'paid' && <a href={saved.checkout_url} target="_blank" rel="noreferrer">Open M-Pesa or card checkout</a>}
      <button disabled={busy} onClick={() => update('checkout/refresh')}>Check payment status</button>
      <button disabled={busy} onClick={() => { try { sessionStorage.removeItem(storageKey); sessionStorage.removeItem(`${storageKey}-attempt`) } catch { /* Storage is optional. */ } setSaved(null); setIdempotencyKey(crypto.randomUUID()) }}>Close saved booking</button>
      <p>Keep this tab open to retain access. Closing the saved booking removes access from this browser.</p>
    </> : quoteToken ? <p>Loading your quotation…</p> : safari ? <form onSubmit={create}>
      <label>Name<input name="customer_name" minLength={2} maxLength={200} required autoComplete="name" /></label>
      <label>Email<input name="email" type="email" required autoComplete="email" /></label>
      <label>Phone<input name="phone" minLength={7} maxLength={30} required autoComplete="tel" /></label>
      <label>Travel date<input name="travel_date" type="date" required /></label>
      <label>Guests<input name="number_of_guests" type="number" min="1" max="1000" defaultValue="1" required /></label>
      <p>The server calculates your total from the listed price and pricing basis.</p>
      <button disabled={busy}>Save booking and show total</button>
    </form> : <p>Select an experience to start a booking.</p>}
    {onClose && <button disabled={busy} onClick={onClose}>Close checkout panel</button>}
  </section>
}
