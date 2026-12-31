import { useState } from 'react'
import BookingRequest from './BookingRequest.jsx'

export default function TripRequest({ experiences, loading, error, retry }) {
  const [selectedId, setSelectedId] = useState('')
  const [formKey, setFormKey] = useState(0)
  const selected = experiences.find(experience => String(experience.id) === selectedId) || null
  return <section id="enquiry" className="home-enquiry coast-section" aria-labelledby="trip-request-heading">
    <p className="coast-eyebrow">Trip request</p>
    <h2 id="trip-request-heading">Plan my trip</h2>
    <p>Send your dates and preferred experience. Kim replies with availability and a clear quote in KES.</p>
    <BookingRequest key={formKey} safari={selected} experiences={experiences}
      onExperienceChange={experience => setSelectedId(String(experience.id))}
      catalogueLoading={loading} catalogueError={error} onRetry={retry} focusOnMount={false}
      onClose={() => { setSelectedId(''); setFormKey(value => value + 1) }} />
  </section>
}
