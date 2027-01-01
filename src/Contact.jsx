import SiteHeader from './SiteHeader.jsx'
import useBusinessContact from './lib/useBusinessContact.js'
import './Transport.css'

// Source: completed Kims Safaris Client Questionnaire (1).docx, section 6.
// User confirmed the same phone number for WhatsApp on 10 November 2026.
// Street address and opening hours are unconfirmed.
export default function Contact() {
  const contact = useBusinessContact()
  return <>
    <SiteHeader contact />
    <main id="main-content" className="contact-page" tabIndex={-1}>
      <p className="car-hire__eyebrow">Let’s plan your journey</p>
      <h1>Contact Us</h1>
      <p>Speak to Kim about safari experiences, transport and car hire. Share your travel dates, route and group size to help us prepare your quote.</p>
      <dl className="contact-methods">
        <div><dt>Call Kim</dt><dd><a href={`tel:${contact.phone}`}>{contact.phone === '+254725841404' ? '0725 841 404' : contact.phone}</a></dd></div>
        <div><dt>WhatsApp</dt><dd><a href={`https://wa.me/${contact.phone.slice(1)}`}>Message Kim on WhatsApp</a></dd></div>
        <div><dt>Email</dt><dd><a href={`mailto:${encodeURIComponent(contact.email)}`}>{contact.email}</a></dd></div>
        <div><dt>Location</dt><dd>Watamu, Kenya</dd></div>
      </dl>
      <h2>Have a trip in mind?</h2>
      <p>Choose an experience to send a booking request, or share your journey details through our transport enquiry form. Kim will confirm availability and pricing before booking.</p>
      <div className="transport-actions"><a className="transport-action" href="/#safaris">Explore experiences</a><a className="transport-action transport-action--secondary" href="/transport">Request a transport quote</a></div>
    </main>
  </>
}
