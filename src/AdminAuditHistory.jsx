import { useState } from 'react'
import useAdminData from './lib/useAdminData.js'
import { kenyaTime, label } from './lib/adminFormat.js'

export default function AdminAuditHistory({ path, revision }) {
  const [retry, setRetry] = useState(0)
  const { data, loading, error } = useAdminData(path, `${revision}:${retry}`)
  const invalid = !loading && !error && !Array.isArray(data?.history)
  return (
    <div className="admin-audit">
      <h4>Status history</h4>
      {loading && <p role="status">Loading history…</p>}
      {(error || invalid) && <p role="alert">{error || 'Unexpected history response.'}</p>}
      {!loading && <button type="button" onClick={() => setRetry((value) => value + 1)}>Refresh history</button>}
      {!loading && !error && !invalid && (data.history.length === 0 ? <p>No recorded status changes.</p> : (
        <ol>{data.history.map((entry) => (
          <li key={entry.id}>
            <p>{label(entry.previous_status)} → {label(entry.new_status)}</p>
            <p>{kenyaTime(entry.created_at)}</p>
            <p>Administrator ID: <span className="admin-user-id">{entry.admin_user_id}</span></p>
          </li>
        ))}</ol>
      ))}
    </div>
  )
}
