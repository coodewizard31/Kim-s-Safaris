import { useState } from 'react'
import useAdminData from './lib/useAdminData.js'

export default function AdminPayments() {
  const [revision, setRevision] = useState(0)
  const { data, loading, error } = useAdminData('/api/payments/records', revision)
  return <section><h2>Payments</h2>
    <p>Payment status is separate from booking confirmation. Sandbox records represent test transactions.</p>
    <button onClick={() => setRevision(value => value + 1)} disabled={loading}>Refresh</button>
    {loading && <p role="status">Loading payments…</p>}
    {error && <p role="alert">{error}</p>}
    {data && <div className="admin-table-scroll"><table><caption>Saved payment records</caption>
      <thead><tr>{['Booking', 'Provider', 'Method', 'Amount', 'Payment status', 'Invoice'].map(x => <th key={x}>{x}</th>)}</tr></thead>
      <tbody>{data.payments.map(p => <tr key={p.id}><td>{p.booking_id}</td><td>{p.provider}</td><td>{p.payment_method}</td>
        <td>{p.currency} {p.amount}</td><td>{p.status}</td><td>{p.transaction_reference || 'Awaiting provider invoice'}</td></tr>)}</tbody>
    </table>{data.total === 0 && <p>No payments yet.</p>}</div>}
  </section>
}
