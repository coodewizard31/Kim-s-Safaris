import { useEffect, useRef, useState } from 'react'
import { apiUrl } from './lib/apiUrl.js'
import { coastalHero, experienceImage } from './lib/experienceImage.js'
import { safariPrice } from './lib/safariPrice.js'
import SiteHeader from './SiteHeader.jsx'
import SiteFooter from './SiteFooter.jsx'
import BookingRequest from './BookingRequest.jsx'
import PaymentCheckout from './PaymentCheckout.jsx'
import { paymentTestingEnabled as sandboxEnabled } from './lib/paymentMode.js'
import './CustomerForms.css'

export default function Home({ catalogue = false, detail = false }) {
  const [safaris, setSafaris] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('all')
  const [departure, setDeparture] = useState('all')
  const [sort, setSort] = useState('featured')
  const [bookingSafari, setBookingSafari] = useState(null)
  const [checkoutSafari, setCheckoutSafari] = useState(null)
  const trigger = useRef(null)
  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      try {
        const response = await fetch(apiUrl('/api/safaris/'), { signal: controller.signal })
        if (!response.ok) throw new Error('Unable to load experiences. Please try again.')
        const data = await response.json()
        if (!Array.isArray(data.safaris)) throw new Error('The experience response has an unexpected format.')
        setSafaris(data.safaris)
      } catch (err) { if (!controller.signal.aborted) setError(err.message) }
      finally { if (!controller.signal.aborted) setLoading(false) }
    }
    load()
    return () => controller.abort()
  }, [reload])
  const selected = detail ? safaris.find(s => String(s.id) === new URLSearchParams(window.location.search).get('id')) : null
  const filtered = safaris.filter(s => (!search || `${s.name} ${s.description || ''}`.toLowerCase().includes(search.toLowerCase())) && (category === 'all' || category === s.category) && (departure === 'all' || departure === s.departure_location))
  const amount = s => s.price == null || Number(s.price) <= 0 ? Infinity : Number(s.price)
  if (sort !== 'featured') filtered.sort((a,b) => sort === 'low' ? amount(a)-amount(b) : (Number.isFinite(amount(a)) ? Number.isFinite(amount(b)) ? amount(b)-amount(a) : -1 : 1))
  function request(safari, event) { trigger.current = event.currentTarget; setBookingSafari(safari) }
  const Heading = catalogue || detail ? 'h1' : 'h2'
  const reset = () => { setSearch(''); setCategory('all'); setDeparture('all'); setSort('featured') }
  return <><SiteHeader /><main id="main-content" tabIndex={-1} className="coast-main">
    {!catalogue && !detail && <section className="coast-hero"><div><p className="coast-eyebrow">Watamu · Malindi · Kilifi</p><h1>The coast,<br /><em>your way.</em></h1><p>Mangrove creeks, Swahili history and days on the ocean. Explore Kenya’s coast with transport arranged by Kim.</p><div className="coast-actions"><a className="coast-button" href="/experiences">Explore experiences</a><a className="coast-link" href="/contact">Plan my trip ↗</a></div><p className="coast-caption">Local journeys. A personal connection.</p></div><figure className="coast-hero-photo"><img src={coastalHero.src} alt={coastalHero.alt} width="1376" height="768" fetchPriority="high" /><figcaption>Along the Indian Ocean · Illustrative imagery</figcaption></figure></section>}
    <section className="coast-section" id="safaris">
      <p className="coast-eyebrow">{detail ? 'Your coastal day' : 'Choose your next day out'}</p>
      <Heading className={catalogue || detail ? '' : 'coast-section-title'}>{detail ? selected?.name || 'Experience' : catalogue ? 'Coastal experiences' : 'Days out along the coast'}</Heading>
      <p className="coast-intro">Send a booking request. Kim will confirm availability, pickup arrangements and the final quote before booking.</p>
      {loading && <p role="status">Loading experiences…</p>}
      {error && <div role="alert"><p>{error}</p><button onClick={() => { setError(''); setLoading(true); setReload(n => n+1) }}>Retry experiences</button></div>}
      {detail && !loading && !error && (selected ? <div className="coast-detail"><div><a href="/experiences">← All experiences</a><img className="coast-detail-photo" src={experienceImage(selected).src} alt={experienceImage(selected).alt} width="1200" height="896" /><p className="coast-description">{selected.description}</p><dl><dt>Departure</dt><dd>{selected.departure_location || 'To be confirmed'}</dd><dt>Duration</dt><dd>{selected.duration || 'To be confirmed'}</dd></dl><h2>Pickup arrangements</h2><p>Share your coastal pickup town when you contact Kim. Final arrangements and any distance-related adjustment require confirmation before booking.</p></div><aside><p className="coast-eyebrow">Your experience</p><h2>{safariPrice(selected)}</h2><p>Transport and entry arrangements are confirmed with your quote.</p><button className="coast-button" onClick={e => request(selected,e)}>Request booking</button><a href="/contact">Ask Kim a question</a></aside></div> : <div role="status"><p>This experience is unavailable.</p><a href="/experiences">Browse published experiences</a></div>)}
      {!detail && <><div className="coast-filters"><label>Search experiences<input value={search} onChange={e => setSearch(e.target.value)} placeholder="A place or experience" type="search" /></label><label>Departure<select value={departure} onChange={e => setDeparture(e.target.value)}><option value="all">All departures</option>{[...new Set(safaris.map(s=>s.departure_location).filter(Boolean))].map(v=><option key={v}>{v}</option>)}</select></label><label>Experience type<select value={category} onChange={e => setCategory(e.target.value)}><option value="all">All experiences</option><option value="coastal_experience">Coastal Experiences</option><option value="wildlife_safari">Wildlife Safaris</option></select></label><label>Sort<select value={sort} onChange={e=>setSort(e.target.value)}><option value="featured">Featured</option><option value="low">Price: low to high</option><option value="high">Price: high to low</option></select></label><button onClick={reset}>Reset filters</button></div>
      {!loading && !error && <><p role="status" className="coast-count">{filtered.length} {filtered.length === 1 ? 'experience' : 'experiences'}</p>{filtered.length ? <div className="safari-grid">{filtered.map(safari => <article className="safari-card" key={safari.id}><img className="coast-card-photo" src={experienceImage(safari).src} alt={experienceImage(safari).alt} width="1200" height="800" loading="lazy" decoding="async" /><div className="coast-card-body"><p className="coast-eyebrow">{safari.departure_location || 'Arranged with Kim'}</p><h2><a href={`/experience?id=${encodeURIComponent(safari.id)}`}>{safari.name}</a></h2><p className="coast-card-description">{safari.description}</p><p className="coast-price">{safariPrice(safari)}</p><div className="coast-actions"><button onClick={e=>request(safari,e)}>Request booking</button><a href={`/experience?id=${encodeURIComponent(safari.id)}`}>View experience ↗</a></div>{sandboxEnabled && <button onClick={()=>setCheckoutSafari(safari)}>Book and pay (test)</button>}</div></article>)}</div> : <div className="coast-empty"><h2>No matching experiences</h2><p>Try another search or reset your filters.</p><button onClick={reset}>Show all experiences</button></div>}</>}
      </>}
      {bookingSafari && <BookingRequest key={bookingSafari.id} safari={bookingSafari} onClose={()=>{setBookingSafari(null); trigger.current?.focus()}} />}
      {sandboxEnabled && <PaymentCheckout key={checkoutSafari?.id || 'resume'} safari={checkoutSafari} onClose={()=>setCheckoutSafari(null)} />}
    </section>
    {!detail && <><section className="coast-route"><p className="coast-eyebrow">Your coastal route</p><h2>Three towns.<br />A coast worth exploring.</h2><div><p><strong>Kilifi</strong><span>Creek views and coastal stops.</span></p><p><strong>Watamu</strong><span>Mangroves, heritage and ocean outings.</span></p><p><strong>Malindi</strong><span>Coastal landmarks and inland journeys.</span></p></div></section><section className="coast-section coast-story"><div><p className="coast-eyebrow">Your coast, with Kim</p><h2>A local connection,<br />from arrival onwards.</h2></div><div><p>Kim arranges coastal experiences with his own transport. Share your dates, group size and pickup town, and plan your journey together.</p><a className="coast-button" href="/transport">Request a transfer</a><a className="coast-link" href="/contact">Talk to Kim ↗</a></div></section></>}
  </main><SiteFooter /></>
}
