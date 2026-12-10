import { useEffect, useRef, useState } from 'react'
import { apiUrl } from './lib/apiUrl.js'
import SiteHeader from './SiteHeader.jsx'
import './Transport.css'
import PaymentCheckout from './PaymentCheckout.jsx'
import BookingRequest from './BookingRequest.jsx'
import './CustomerForms.css'

const sandboxEnabled = import.meta.env.DEV && import.meta.env.VITE_ENABLE_PAYMENT_SANDBOX === 'true'

const categoryLabels = {
  wildlife_safari: 'Wildlife Safari',
  coastal_experience: 'Coastal Experience',
}

const pricingLabels = {
  per_person: 'per person',
  per_group: 'per group',
  per_person_sharing: 'per person sharing a room',
}

function Home() {
  const [safaris, setSafaris] = useState([])
  const [checkoutSafari, setCheckoutSafari] = useState(null)
  const [bookingSafari, setBookingSafari] = useState(null)
  const bookingTrigger = useRef(null)
  const [reload, setReload] = useState(0)
  const [category, setCategory] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    async function loadSafaris() {
      try {
        const response = await fetch(apiUrl('/api/safaris/'), {
          signal: controller.signal,
        })

        if (!response.ok) {
          throw new Error('Unable to load experiences. Please try again later.')
        }

        const data = await response.json()

        if (!Array.isArray(data.safaris)) {
          throw new Error('The experience response has an unexpected format.')
        }

        setSafaris(data.safaris)
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err.message)
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      }
    }

    loadSafaris()

    return () => controller.abort()
  }, [reload])

  const visibleSafaris = safaris.filter(
    (safari) => category === 'all' || safari.category === category,
  )

  return (
    <>
      <SiteHeader />

      <main id="main-content" tabIndex={-1}>
        <section
          className="safari-hero"
          id="home"
          aria-labelledby="hero-title"
        >
          <div className="safari-hero__content">
            <p className="safari-hero__eyebrow">Kim’s Safaris</p>

            <h1 id="hero-title">Your next adventure starts here.</h1>

            <p className="safari-hero__description">
              From wildlife safaris to coastal experiences, find a trip
              to suit you.
            </p>

            <a className="safari-button" href="#safaris">
              Browse Experiences
            </a>
          </div>
        </section>

        <section
          className="safari-packages"
          id="safaris"
          aria-labelledby="safaris-title"
        >
          <p className="safari-packages__eyebrow">Find your adventure</p>
          <h2 id="safaris-title">Explore our experiences</h2>

          <p className="safari-development-note">
            Send a booking request. Kim will confirm availability and pricing before booking.
          </p>

          {bookingSafari && <BookingRequest key={bookingSafari.id} safari={bookingSafari} onClose={() => {
            setBookingSafari(null)
            bookingTrigger.current?.focus()
          }} />}
          {sandboxEnabled && <PaymentCheckout key={checkoutSafari?.id || "resume"} safari={checkoutSafari} onClose={() => setCheckoutSafari(null)} />}

          <div
            className="safari-filters"
            role="group"
            aria-label="Filter experiences"
          >
            {[
              ['all', 'All experiences'],
              ['wildlife_safari', 'Wildlife Safaris'],
              ['coastal_experience', 'Coastal Experiences'],
            ].map(([value, label]) => (
              <button
                key={value}
                type="button"
                aria-pressed={category === value}
                onClick={() => setCategory(value)}
              >
                {label}
              </button>
            ))}
          </div>

          {loading && <p role="status">Loading experiences…</p>}

          {error && <div><p role="alert">{error}</p><button type="button" onClick={() => { setLoading(true); setError(''); setReload((value) => value + 1) }}>Retry experiences</button></div>}

          {!loading && !error && (
            <>
              <p className="safari-results" role="status">
                {visibleSafaris.length}{' '}
                {visibleSafaris.length === 1 ? 'experience' : 'experiences'}
              </p>

              {visibleSafaris.length === 0 ? (
                <p>No experiences are available in this category yet.</p>
              ) : (
                <div className="safari-grid">
                  {visibleSafaris.map((safari) => (
                    <article className="safari-card" key={safari.id}>
                      <p className="safari-card__category">
                        {categoryLabels[safari.category] || 'Uncategorised'}
                      </p>

                      <h3>{safari.name}</h3>

                      <dl className="safari-card__details">
                        <div>
                          <dt>Departure</dt>
                          <dd>
                            {safari.departure_location || 'To be confirmed'}
                          </dd>
                        </div>
                        <div>
                          <dt>Duration</dt>
                          <dd>{safari.duration || 'To be confirmed'}</dd>
                        </div>
                      </dl>

                      <p className="safari-card__description">
                        {safari.description}
                      </p>

                      <p className="safari-card__price">
                        {new Intl.NumberFormat('en-KE', {
                          style: 'currency',
                          currency: safari.currency,
                        }).format(Number(safari.price))}
                      </p>

                      <p className="safari-card__pricing-basis">
                        {pricingLabels[safari.pricing_basis] ||
                          'Pricing basis to be confirmed'}
                      </p>
                    <button type="button" onClick={(event) => {
                      bookingTrigger.current = event.currentTarget
                      setBookingSafari(safari)
                    }}>Request booking</button>
                    {sandboxEnabled && <button type="button" onClick={() => setCheckoutSafari(safari)}>Book in sandbox</button>}
                    </article>
                  ))}
                </div>
              )}
            </>
          )}
        </section>
        <section className="transport-teaser" id="car-hire" aria-labelledby="transport-teaser-title">
          <div className="transport-teaser__art" aria-hidden="true"><span>Malindi · Watamu</span><p>The journey<br />starts here.</p><svg viewBox="0 0 400 90" focusable="false"><path d="M0 70C90 70 60 10 160 20S230 85 400 25" /></svg></div>
          <div><p className="car-hire__eyebrow">Beyond the safari</p><h2 id="transport-teaser-title">Your route. Your next stop.</h2><p>Planning a transfer or a coastal journey? Browse vehicle options and send your trip details for a quote.</p><a className="transport-action" href="/transport">Explore transport & car hire</a><p className="transport-small">Availability and pricing confirmed before booking.</p></div>
        </section>
      </main>
    </>
  )
}

export default Home
