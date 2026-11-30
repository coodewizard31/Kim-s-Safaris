export function matchesRecord(record, query, status) {
  if (status && record.status !== status) return false
  const search = query.trim().toLowerCase()
  if (search.startsWith('#')) return String(record.id) === search.slice(1)
  return [record.id, record.customer_name, record.email, record.phone, record.safari_name, record.vehicle, record.pickup_location, record.destination]
    .some((value) => String(value ?? '').toLowerCase().includes(search))
}
