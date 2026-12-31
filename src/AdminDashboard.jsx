import { useState } from 'react'
import AdminPayments from './AdminPayments.jsx'
import AdminOverview from './AdminOverview.jsx'
import AdminBookings from './AdminBookings.jsx'
import AdminVehicleEnquiries from './AdminVehicleEnquiries.jsx'
import AdminPrices from './AdminPrices.jsx'

const pages = [
  ['overview', 'Overview'], ['bookings', 'Bookings & enquiries'],
  ['enquiries', 'Fleet & Transfers'], ['experiences', 'Experiences & Pricing'],
  ['customers', 'Customers'], ['payments', 'Payments'], ['analytics', 'Analytics'], ['partners', 'Partner Assignments'], ['settings', 'Settings & Activity'],
]

export default function AdminDashboard() {
  const [page, setPage] = useState('overview')
  const [menuOpen,setMenuOpen]=useState(false)
  const [recordId, setRecordId] = useState(null)
  function openPage(next, id = null) {
    setRecordId(id)
    setPage(next)
    setMenuOpen(false)
  }
  return (
    <div className="admin-dashboard">
      <button className="admin-menu-button" aria-expanded={menuOpen} aria-controls="admin-menu" onClick={()=>setMenuOpen(!menuOpen)}>{menuOpen ? 'Close admin menu' : 'Open admin menu'}</button>
      <nav id="admin-menu" className={`admin-navigation${menuOpen ? ' is-open' : ''}`} aria-label="Administrator dashboard">
        {pages.map(([id, title]) => <button type="button" key={id} aria-current={page === id ? 'page' : undefined}
          onClick={() => openPage(id)}>{title}</button>)}
        <a className="admin-public-link" href="/">View public catalogue ↗</a>
      </nav>
      <div className="admin-content" key={`${page}-${recordId ?? ''}`}>
        {['customers','analytics','partners','settings'].includes(page) && <section className="admin-empty"><h2>{pages.find(([id])=>id===page)[1]}</h2><p>{({customers: 'A customer directory is not connected yet. Customer contact details remain available within authorised booking and transfer records.', analytics: 'Reporting is not connected yet. Review current request counts in Overview.', partners: 'Partner assignments are not connected yet. No supplier directory has been added.', settings: 'Both administrators use the same administrator permissions through separate accounts. Status activity history is available within each booking and transfer record. Expanded settings and catalogue activity history require backend support.'})[page]}</p><button type="button" onClick={()=>openPage(page === 'analytics' ? 'overview' : 'bookings')}>Open existing records</button></section>}
        {page === 'payments' && <AdminPayments />}
        {page === 'overview' && <AdminOverview onOpen={openPage} />}
        {page === 'bookings' && <AdminBookings initialId={recordId} />}
        {page === 'enquiries' && <AdminVehicleEnquiries initialId={recordId} />}
        {page === 'experiences' && <AdminPrices />}
      </div>
    </div>
  )
}
