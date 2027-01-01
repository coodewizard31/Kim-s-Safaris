import { useState } from 'react'
import useAdminData from './lib/useAdminData.js'
import { kenyaTime, label } from './lib/adminFormat.js'
import { paymentMoney } from './lib/adminPreview.js'

function PaymentRecords({ payments, onOpenBooking }) {
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const [selectedId, setSelectedId] = useState(null)
  const statuses = [...new Set(payments.map(payment => payment.status))].sort()
  const visible = payments.filter(payment => (!status || payment.status === status) &&
    [payment.booking_id, payment.transaction_reference, payment.provider, payment.payment_method].join(' ').toLowerCase().includes(query.trim().toLowerCase()))
  const selected = payments.find(payment => payment.id === selectedId)
  const method = value => ({ mobile_money: 'Mobile money', hosted_checkout: 'Hosted checkout', card: 'Card' })[value] || label(value || 'Not recorded')
  return <>
    <div className="workspace-summary">{[['Records', payments.length], ['Paid', payments.filter(p => p.status === 'paid').length], ['Pending', payments.filter(p => p.status === 'pending').length]].map(([name, count]) => <div key={name}><span>{name}</span><strong>{count}</strong></div>)}</div>
    <div className="admin-filters"><div className="admin-field"><label htmlFor="payment-search">Search payments</label><input id="payment-search" type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Booking number, reference or method" /></div>
      <div className="admin-field"><label htmlFor="payment-status">Payment status</label><select id="payment-status" value={status} onChange={event => setStatus(event.target.value)}><option value="">All statuses</option>{statuses.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></div></div>
    <div className="workspace-card payment-ledger"><div className="workspace-card-heading"><h3>Payment records</h3><span>{visible.length} of {payments.length}</span></div>
      {visible.length === 0 ? <p className="workspace-empty">{payments.length ? 'No payments match your filters.' : 'No payment records yet.'}</p> : <ul className="payment-list">{visible.map(payment => <li key={payment.id}>
        <button className={`payment-row${selectedId === payment.id ? ' is-selected' : ''}`} aria-label={`View payment #${payment.id}`} aria-expanded={selectedId === payment.id} onClick={() => setSelectedId(selectedId === payment.id ? null : payment.id)}>
          <span><strong>Booking #{payment.booking_id}</strong><small>{payment.provider === 'paystack_test' ? 'Paystack · Test' : label(payment.provider)}</small></span>
          <span>{method(payment.payment_method)}</span><strong>{paymentMoney(payment.amount, payment.currency)}</strong>
          <span className={`admin-status admin-status-${payment.status}`}>{label(payment.status)}</span><span className="payment-detail-cue">{selectedId === payment.id ? 'Close details' : 'View details'}</span>
        </button>
        {selected?.id === payment.id && <div className="payment-details" role="region" aria-label={`Payment #${payment.id} details`}>
          <dl className="admin-detail-grid"><div><dt>Payment record</dt><dd>#{payment.id}</dd></div><div><dt>Created</dt><dd>{kenyaTime(payment.created_at)}</dd></div><div className="payment-reference"><dt>Transaction reference</dt><dd>{payment.transaction_reference || 'No transaction reference recorded'}</dd></div></dl>
          <p>Payment status and booking confirmation are recorded separately.</p>
          {onOpenBooking && <button type="button" onClick={() => onOpenBooking(payment.booking_id)}>Open booking #{payment.booking_id}</button>}
        </div>}
      </li>)}</ul>}
    </div>
  </>
}

function SavedPayments({ onOpenBooking }) {
  const [revision, setRevision] = useState(0)
  const { data, loading, error } = useAdminData('/api/payments/records', revision)
  const invalid = !loading && !error && (!Array.isArray(data?.payments) || data.payments.some(p => !Number.isInteger(p?.id) || !Number.isInteger(p.booking_id) || typeof p.status !== 'string'))
  return <><div className="workspace-toolbar"><p>Saved records only. Test transactions are labelled.</p><button type="button" onClick={() => setRevision(value => value + 1)} disabled={loading}>Refresh payments</button></div>
    {loading && <p role="status">Loading payments…</p>}{(error || invalid) && <p role="alert">{error || 'Unexpected payment response. Refresh to try again.'}</p>}
    {!loading && !error && !invalid && <PaymentRecords key={revision} payments={data.payments} onOpenBooking={onOpenBooking} />}
  </>
}
export default function AdminPayments({ sample, onOpenBooking }) {
  return <div className="admin-workspace"><div className="admin-page-heading"><div><p className="request-eyebrow">Payment records</p><h2>Payments</h2><p>Review payment status and follow through to the booking.</p></div></div>
    {sample ? <PaymentRecords payments={sample} /> : <SavedPayments onOpenBooking={onOpenBooking} />}
  </div>
}
