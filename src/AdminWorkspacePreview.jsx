import { useState } from 'react'
import { sampleCustomers, samplePayments, paymentMoney } from './lib/adminPreview.js'

function CustomersPreview() {
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState(sampleCustomers[0])
  const visible = sampleCustomers.filter(customer => `${customer.name} ${customer.email} ${customer.phone}`.toLowerCase().includes(query.toLowerCase().trim()))
  return <><div className="admin-field"><label htmlFor="customer-search">Search customers</label><input id="customer-search" type="search" placeholder="Name, email or phone" value={query} onChange={event => setQuery(event.target.value)} /></div>
    <div className="workspace-split"><div className="workspace-card"><div className="workspace-card-heading"><h3>Customer directory</h3><span>{visible.length} customers</span></div><ul className="preview-customer-list">{visible.map(customer => <li key={customer.id}><button aria-pressed={customer.id === selected.id} onClick={() => setSelected(customer)}><strong>{customer.name}</strong><span>{customer.email}</span><small>{customer.requests.length} requests</small></button></li>)}</ul>{!visible.length && <p className="workspace-empty">No customers match your search.</p>}</div>
      <div className="workspace-card workspace-detail"><h3>{selected.name}</h3><dl className="admin-detail-grid"><div><dt>Email</dt><dd>{selected.email}</dd></div><div><dt>Phone</dt><dd>{selected.phone}</dd></div></dl><h4>Bookings & transfers</h4><ul className="preview-request-history">{selected.requests.map(request => <li key={request.id}><div><strong>{request.title}</strong><span>{request.id} · {request.type}</span><span>{request.date}</span>{samplePayments.filter(payment => `BK-${payment.booking_id}` === request.id).map(payment => <span key={payment.id}>Payment: {paymentMoney(payment.amount, payment.currency)} · {payment.status}</span>)}</div><span className={`admin-status admin-status-${request.status.toLowerCase()}`}>{request.status}</span></li>)}</ul><p className="workspace-footnote">Requests stay together, while each booking and payment keeps its own status.</p></div></div>
  </>
}
const reporting = {
  'January 2027': { bookings: [3, 5, 4, 6], transfers: [2, 3, 2, 4] },
  'December 2026': { bookings: [2, 4, 3, 5], transfers: [1, 2, 3, 2] },
}
function AnalyticsPreview() {
  const [period, setPeriod] = useState('January 2027')
  const report = reporting[period]
  const bookings = report.bookings.reduce((a, b) => a + b, 0)
  const transfers = report.transfers.reduce((a, b) => a + b, 0)
  return <><div className="workspace-toolbar"><p>Illustrative request counts. No live reporting is connected.</p><div className="admin-field"><label htmlFor="report-period">Reporting period</label><select id="report-period" value={period} onChange={event => setPeriod(event.target.value)}>{Object.keys(reporting).map(value => <option key={value}>{value}</option>)}</select></div></div>
    <div className="workspace-summary"><div><span>Safari requests</span><strong>{bookings}</strong></div><div><span>Transfer enquiries</span><strong>{transfers}</strong></div><div><span>Total requests</span><strong>{bookings + transfers}</strong></div></div>
    <div className="workspace-card workspace-detail"><h3>Requests by week</h3><p className="chart-legend"><span>Safari bookings</span><span>Transfer enquiries</span></p><div className="preview-chart" role="img" aria-label={`${period} sample weekly requests. Safari: ${report.bookings.join(', ')}. Transfers: ${report.transfers.join(', ')}.`}>{report.bookings.map((value, index) => <div className="chart-week" key={index}><div className="chart-bars"><span className="chart-booking" style={{ height: `${value * 22}px` }}><b>{value}</b></span><span className="chart-transfer" style={{ height: `${report.transfers[index] * 22}px` }}><b>{report.transfers[index]}</b></span></div><span>Week {index + 1}</span></div>)}</div></div>
    <p className="workspace-footnote">Sample counts show requests, not completed trips or profit.</p>
  </>
}
const partnerOptions = { Driver: 'Sample driver A', Guide: 'Sample guide B', Supplier: 'Sample supplier C' }
function PartnersPreview() {
  const [assigned, setAssigned] = useState({ Driver: 'Unassigned', Guide: 'Unassigned', Supplier: 'Unassigned' })
  const [role, setRole] = useState('Driver')
  const [choice, setChoice] = useState(partnerOptions.Driver)
  const [message, setMessage] = useState('')
  return <div className="workspace-split"><div className="workspace-card workspace-detail"><h3>Assignment queue</h3><div className="preview-assignment"><span className="admin-status admin-status-pending">Coordination preview</span><h4>Malindi → Watamu</h4><p>TR-801 · 11 Jan 2027, 10:30 EAT</p><p>4 passengers · Toyota Noah requested</p></div><h4>Assigned partners</h4><ul className="preview-directory">{Object.entries(assigned).map(([name, value]) => <li key={name}><strong>{name}</strong><span>{value}</span></li>)}</ul><p className="workspace-footnote">A vehicle preference does not confirm vehicle allocation or availability. Add only the services a request needs.</p></div>
    <div className="workspace-card workspace-detail"><h3>Assign a partner</h3><form className="preview-form" onSubmit={event => { event.preventDefault(); setAssigned(current => ({ ...current, [role]: choice })); setMessage(`${role} preview updated. Nothing was saved or sent.`) }}><label htmlFor="partner-role">Service role</label><select id="partner-role" value={role} onChange={event => { setRole(event.target.value); setChoice(partnerOptions[event.target.value]) }}>{Object.keys(partnerOptions).map(name => <option key={name}>{name}</option>)}</select><label htmlFor="partner-choice">Partner</label><select id="partner-choice" value={choice} onChange={event => setChoice(event.target.value)}><option>{partnerOptions[role]}</option><option>Unassigned</option></select><button type="submit">Apply to preview</button></form>{message && <p role="status">{message}</p>}<h4>Partner directory</h4><ul className="preview-directory">{Object.entries(partnerOptions).map(([name, value]) => <li key={name}><strong>{value}</strong><span>{name} · Fictional contact</span></li>)}</ul><p className="workspace-footnote">Confirm partner availability before assigning a service. This preview sends no notifications.</p></div></div>
}
function SettingsPreview() {
  const [masked, setMasked] = useState(true)
  return <div className="settings-preview-grid"><div className="workspace-card workspace-detail"><h3>Administrator access</h3><p>Separate accounts. Equal administrator permissions.</p><ul className="preview-directory"><li><strong>Sample administrator A</strong><span>Administrator · Preview identity</span></li><li><strong>Sample administrator B</strong><span>Administrator · Preview identity</span></li></ul><p className="workspace-footnote">Each administrator uses a separate sign-in.</p></div>
    <div className="workspace-card workspace-detail"><h3>Privacy & record access</h3><p>Keep contact details inside authorised request records.</p><label className="preview-toggle"><input type="checkbox" checked={masked} onChange={event => setMasked(event.target.checked)} /> Mask sample contact details</label><div className="privacy-example"><span>Sample guest A</span><strong>{masked ? 'g••••••@example.test' : 'guest-a@example.test'}</strong></div><p className="workspace-footnote">Masking changes this sample only. A retention schedule, deletion process and privacy policy require separate agreement and implementation.</p></div>
    <div className="workspace-card workspace-detail"><h3>Activity history</h3><ol className="preview-settings-history"><li><strong>Booking BK-701: Pending → Confirmed</strong><span>Sample administrator A · 1 Jan 2027, 11:20 EAT</span></li><li><strong>Transfer TR-801: Pending → Contacted</strong><span>Sample administrator B · 1 Jan 2027, 11:30 EAT</span></li></ol><p className="workspace-footnote">Sample status changes from bookings and transfers.</p></div>
    <div className="workspace-card workspace-detail"><h3>Payment controls</h3><p className="admin-status admin-status-pending">Payments disabled</p><p>No activation switch is included in this preview.</p><p className="workspace-footnote">Payment activation follows a separate tested release.</p></div></div>
}
const copy = {
  customers: ['Customers', 'Contact details and request history in one place.'],
  analytics: ['Analytics', 'A clear view of incoming requests and activity.'],
  partners: ['Partner Assignments', 'Coordinate drivers, guides and other suppliers.'],
  settings: ['Settings & Privacy', 'Administrator access, privacy and activity history.'],
}
export default function AdminWorkspacePreview({ page }) {
  const [title, description] = copy[page]
  return <div className="admin-workspace"><div className="admin-page-heading"><div><p className="request-eyebrow">Workspace preview</p><h2>{title}</h2><p>{description}</p></div></div>
    {page === 'customers' && <CustomersPreview />}{page === 'analytics' && <AnalyticsPreview />}{page === 'partners' && <PartnersPreview />}{page === 'settings' && <SettingsPreview />}
  </div>
}
