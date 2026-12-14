import { useEffect, useState } from 'react'
import adminRequest from './lib/adminRequest.js'

export default function AdminPaymentQuote({ bookingId }) {
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [history, setHistory] = useState(null)
  useEffect(() => {
    let active = true
    adminRequest(`/api/payments/quotes/${bookingId}`).then(data => {
      if (active) setHistory(data.quote)
    }).catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [bookingId])
  async function create(event) {
    event.preventDefault()
    if (busy) return
    const form = new FormData(event.currentTarget)
    if (!window.confirm('Save this agreed total and create a test payment link? The amount cannot be edited afterwards.')) return
    setBusy(true)
    setError('')
    try {
      setResult(await adminRequest(`/api/payments/quotes/${bookingId}`, {
        method: 'POST', body: JSON.stringify({ amount: form.get('amount'), description: form.get('description') }),
      }))
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  return <section aria-label="Quotation payment request">
    <h4>Test quotation payment request</h4>
    <p>Agree the itinerary and total with the customer first. Saving records your identity and time. No message is sent automatically.</p>
    {history && <p>Saved quotation: KES {history.amount}. {history.description} Issued by administrator {history.admin_user_id} at {new Date(history.created_at).toLocaleString('en-KE', { timeZone: 'Africa/Nairobi' })} EAT.</p>}
    {error && <p role="alert">{error}</p>}
    {result ? <><p>KES {result.amount}. Save the private link now. Do not publish it.</p>
      <label>Private test payment link<input readOnly value={result.payment_link} /></label></>
      : <form onSubmit={create}>
        <label>Agreed total for the whole booking (KES)<input name="amount" type="number" min="0.01" step="0.01" max="9999999999.99" required /></label>
        <label>Agreed itinerary and inclusions<textarea name="description" minLength={10} maxLength={1000} required /></label>
        <button disabled={busy}>Save quote and create test payment link</button>
      </form>}
  </section>
}
