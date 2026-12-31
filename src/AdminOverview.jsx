import { useState } from 'react'
import useAdminData from './lib/useAdminData.js'
import { kenyaTime, label } from './lib/adminFormat.js'

export default function AdminOverview({ onOpen }) {
  const [revision, setRevision] = useState(0)
  const { data, loading, error } = useAdminData('/api/admin/overview', revision)
  const metrics = [
    ['total_bookings', 'Total safari bookings', 'bookings'],
    ['pending_bookings', 'Pending safari bookings', 'bookings'],
    ['total_enquiries', 'Total vehicle enquiries', 'enquiries'],
    ['pending_enquiries', 'Pending vehicle enquiries', 'enquiries'],
  ]
  const invalid = !loading && !error && (!data || metrics.some(([key]) => !Number.isInteger(data[key]) || data[key] < 0) ||
    !Array.isArray(data.recent_bookings) || !Array.isArray(data.recent_enquiries))
  return (
    <div>
      <div className="admin-page-heading"><div><p className="coast-eyebrow">Operations overview</p><h2>Today’s requests & recent activity</h2><p>Review incoming trip enquiries, confirm arrangements, and track saved records.</p></div>
        <button type="button" disabled={loading} onClick={() => setRevision((value) => value + 1)}>Refresh overview</button></div>
      {loading && <p role="status">Loading overview…</p>}
      {(error || invalid) && <p role="alert">{error || 'Unexpected overview response. Refresh to try again.'}</p>}
      {!loading && !error && !invalid && <>
        <div className="admin-metrics">{metrics.map(([key, title, page]) => (
          <div className="admin-metric" key={key}><p>{title}</p><strong>{data[key]}</strong>
            <button type="button" onClick={() => onOpen(page)}>View {page === 'bookings' ? 'bookings' : 'enquiries'}</button></div>
        ))}</div>
        <div className="admin-recent-grid">{[['bookings', 'Recent bookings', data.recent_bookings], ['enquiries', 'Recent vehicle enquiries', data.recent_enquiries]].map(([page, title, records]) => (
          <div className="admin-recent" key={page}><h3>{title}</h3>
            {records.length === 0 ? <p>No records yet.</p> : <ul>{records.map((record) => (
              <li key={record.id}><button type="button" onClick={() => onOpen(page, record.id)}>#{record.id} · {record.customer_name}</button>
                <p>{page === 'bookings' ? record.safari_name || 'Experience unavailable' : label(record.vehicle)}</p>
                <p>{label(record.status)} · {kenyaTime(record.created_at)}</p></li>
            ))}</ul>}
          </div>
        ))}</div>
      </>}
    </div>
  )
}
