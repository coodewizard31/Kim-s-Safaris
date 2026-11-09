import AdminRecordManager from './AdminRecordManager.jsx'

export default function AdminBookings({ initialId }) {
  return <AdminRecordManager kind="booking" initialId={initialId} />
}
