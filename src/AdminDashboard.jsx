import { useState } from 'react'
import AdminPayments from './AdminPayments.jsx'
import AdminOverview from './AdminOverview.jsx'
import AdminBookings from './AdminBookings.jsx'
import AdminVehicleEnquiries from './AdminVehicleEnquiries.jsx'
import AdminPrices from './AdminPrices.jsx'
import AdminWorkspacePreview from './AdminWorkspacePreview.jsx'
import AdminWorkspace, { WorkspaceAlerts } from './AdminWorkspace.jsx'
import { isAdminPreviewEnvironment, isSavedWorkspaceEnabled, samplePayments } from './lib/adminPreview.js'

const pages = [
  ['overview', 'Overview'], ['bookings', 'Bookings & enquiries'],
  ['experiences', 'Experiences & Pricing'], ['enquiries', 'Fleet & Transfers'],
  ['customers', 'Customers'], ['payments', 'Payments'], ['analytics', 'Analytics'], ['partners', 'Partner Assignments'], ['settings', 'Settings & Activity'],
]

export default function AdminDashboard() {
  const [page, setPage] = useState('overview')
  const [menuOpen,setMenuOpen]=useState(false)
  const [recordId, setRecordId] = useState(null)
  const [paymentPreview, setPaymentPreview] = useState(false)
  const [settingsRevision, setSettingsRevision] = useState(0)
  const hostname = window.location.hostname
  const apiOrigin = import.meta.env.VITE_API_ORIGIN || ''
  const previewAllowed = isAdminPreviewEnvironment(hostname, apiOrigin)
  const workspaceEnabled = isSavedWorkspaceEnabled(hostname, apiOrigin, import.meta.env.VITE_ADMIN_WORKSPACE_ENABLED)
  const previewPage = ['customers', 'analytics', 'partners', 'settings'].includes(page)
  function openPage(next, id = null) {
    setPaymentPreview(false)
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
      {workspaceEnabled && <div className="workspace-alert-container"><WorkspaceAlerts revision={settingsRevision} onOpen={openPage} /></div>}
      <div className="admin-content" key={`${page}-${recordId ?? ''}`}>
        {previewAllowed && (previewPage || page === 'payments') && <div className="admin-preview-controls">
          {<div className="preview-mode-switch" role="group" aria-label="Workspace data source"><button type="button" aria-pressed={!paymentPreview} onClick={() => setPaymentPreview(false)}>Saved records</button><button type="button" aria-pressed={paymentPreview} onClick={() => setPaymentPreview(true)}>Sample preview</button></div>}
          {paymentPreview && <div className="admin-preview-banner" role="note"><strong>Sample preview</strong><span>Fictional data. Preview changes reset when you leave. Nothing is saved or sent.</span></div>}
        </div>}
        {previewPage && (workspaceEnabled ? (paymentPreview ? <AdminWorkspacePreview page={page} /> : <AdminWorkspace page={page} onOpen={openPage} onSettingsSaved={() => setSettingsRevision(value => value + 1)} />) : <section className="admin-empty"><h2>{pages.find(([id]) => id === page)[1]}</h2><p>This workspace is not connected yet. Review existing customer details and activity inside booking and transfer records.</p><button type="button" onClick={() => openPage('bookings')}>Open existing records</button></section>)}
        {page === 'payments' && <AdminPayments key={paymentPreview ? 'sample' : 'saved'} sample={previewAllowed && paymentPreview ? samplePayments : null} onOpenBooking={id => openPage('bookings', id)} />}
        {page === 'overview' && <AdminOverview onOpen={openPage} />}
        {page === 'bookings' && <AdminBookings initialId={recordId} />}
        {page === 'enquiries' && <AdminVehicleEnquiries initialId={recordId} />}
        {page === 'experiences' && <AdminPrices />}
      </div>
    </div>
  )
}
