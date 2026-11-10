import { useState } from 'react'
import AdminPayments from './AdminPayments.jsx'
import AdminOverview from './AdminOverview.jsx'
import AdminBookings from './AdminBookings.jsx'
import AdminVehicleEnquiries from './AdminVehicleEnquiries.jsx'
import AdminPrices from './AdminPrices.jsx'

const pages = [
  ['overview', 'Overview'], ['payments', 'Payments'], ['bookings', 'Safari Bookings'],
  ['enquiries', 'Vehicle Enquiries'], ['experiences', 'Experiences & Pricing'],
]

export default function AdminDashboard() {
  const [page, setPage] = useState('overview')
  const [recordId, setRecordId] = useState(null)
  function openPage(next, id = null) {
    setRecordId(id)
    setPage(next)
  }
  return (
    <div className="admin-dashboard">
      <nav className="admin-navigation" aria-label="Administrator dashboard">
        {pages.map(([id, title]) => <button type="button" key={id} aria-current={page === id ? 'page' : undefined}
          onClick={() => openPage(id)}>{title}</button>)}
      </nav>
      <div className="admin-content" key={`${page}-${recordId ?? ''}`}>
        {page === 'payments' && <AdminPayments />}
        {page === 'overview' && <AdminOverview onOpen={openPage} />}
        {page === 'bookings' && <AdminBookings initialId={recordId} />}
        {page === 'enquiries' && <AdminVehicleEnquiries initialId={recordId} />}
        {page === 'experiences' && <AdminPrices />}
      </div>
    </div>
  )
}
