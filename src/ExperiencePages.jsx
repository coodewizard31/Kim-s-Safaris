import { useState } from 'react'
import useExperiences from './lib/useExperiences.js'
import { experienceImage } from './lib/experienceImage.js'
import { safariPrice } from './lib/safariPrice.js'
import SiteHeader from './SiteHeader.jsx'
import SiteFooter from './SiteFooter.jsx'
import BookingRequest from './BookingRequest.jsx'
import PaymentCheckout from './PaymentCheckout.jsx'
import { paymentTestingEnabled as sandboxEnabled } from './lib/paymentMode.js'
import ExperienceGallery from './ExperienceGallery.jsx'
import { experienceGroups } from './lib/experienceGroups.js'
import { editorial } from './lib/experienceEditorial.js'

export default function ExperiencePages({ catalogue = false, detail = false }) {
  const {safaris,loading,error,retry}=useExperiences()
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState(new URLSearchParams(window.location.search).get('interest') || 'all')
  const [departure, setDeparture] = useState('all')
  const [sort, setSort] = useState('featured')
  const [bookingSafari, setBookingSafari] = useState(null)
  const [checkoutSafari, setCheckoutSafari] = useState(null)
  const selected = detail ? safaris.find(s => String(s.id) === new URLSearchParams(window.location.search).get('id')) : null
  const filtered = safaris.filter(s => (!search || `${s.name} ${s.description || ''}`.toLowerCase().includes(search.toLowerCase())) && (category === 'all' || category === editorial(s).interest.toLowerCase()) && (departure === 'all' || departure === editorial(s).town))
  const amount = s => s.price == null || Number(s.price) <= 0 ? Infinity : Number(s.price)
  if (sort !== 'featured') filtered.sort((a,b) => sort === 'low' ? amount(a)-amount(b) : (Number.isFinite(amount(a)) ? Number.isFinite(amount(b)) ? amount(b)-amount(a) : -1 : 1))
  function request(safari) { setBookingSafari(safari) }
  const Heading = catalogue || detail ? 'h1' : 'h2'
  const reset = () => { setSearch(''); setCategory('all'); setDeparture('all'); setSort('featured') }
  return <><SiteHeader /><main id="main-content" tabIndex={-1} className={`coast-main${bookingSafari ? " request-open" : ""}`}>
    <section className="coast-section" id="safaris">
      <p className="coast-eyebrow">{detail ? 'Your coastal day' : 'Watamu · Malindi · Kilifi'}</p>
      <Heading className={catalogue || detail ? '' : 'coast-section-title'}>{detail ? selected?.name || 'Experience' : catalogue ? 'Coastal experiences' : 'Days out along the coast'}</Heading>
      <p className="coast-intro">Transport and entry included. Pickup requests accepted from any coastal town, with final arrangements confirmed before booking.</p>
      {loading && <p role="status">Loading experiences…</p>}
      {error && <div role="alert"><p>{error}</p><button onClick={retry}>Retry experiences</button></div>}
      {detail && !loading && !error && (selected ? <div className="coast-detail"><div><a href="/experiences">← All experiences</a><img className="coast-detail-photo" src={experienceImage(selected).src} alt={experienceImage(selected).alt} width="1200" height="896" /><p className="coast-description">{selected.description}</p><dl><dt>Departure</dt><dd>{selected.departure_location || 'To be confirmed'}</dd><dt>Duration</dt><dd>{selected.duration || 'To be confirmed'}</dd></dl><h2>Pickup arrangements</h2><p>Share your coastal pickup town when you contact Kim. Final arrangements and any distance-related adjustment require confirmation before booking.</p></div><aside><p className="coast-eyebrow">Your experience</p><h2>{safariPrice(selected)}</h2><p>Transport and entry arrangements are confirmed with your quote.</p><button className="coast-button detail-request-button" onClick={e => request(selected,e)}>Request this experience</button><a href="/contact">Ask Kim a question</a>{sandboxEnabled && <button onClick={()=>setCheckoutSafari(selected)}>Book and pay (test)</button>}</aside></div> : <div role="status"><p>This experience is unavailable.</p><a href="/experiences">Browse published experiences</a></div>)}
      {!detail && <><div className="experience-browse" role="group" aria-label="Browse by experience type"><button type="button" aria-pressed={category === 'all'} onClick={()=>setCategory('all')}>All experiences <span>({safaris.length})</span></button>{experienceGroups.filter(group=>safaris.some(safari=>editorial(safari).interest.toLowerCase()===group.id)).map(group=><button type="button" key={group.id} aria-pressed={category === group.id} onClick={()=>setCategory(group.id)}>{group.title} <span>({safaris.filter(safari=>editorial(safari).interest.toLowerCase()===group.id).length})</span></button>)}</div><div className="coast-filters"><label>Search experiences<input value={search} onChange={e => setSearch(e.target.value)} placeholder="A place or experience" type="search" /></label><label>Destination<select value={departure} onChange={e => setDeparture(e.target.value)}><option value="all">All destinations</option>{[...new Set(safaris.map(s=>editorial(s).town).filter(Boolean))].map(v=><option key={v}>{v}</option>)}</select></label><label>Interest<select value={category} onChange={e => setCategory(e.target.value)}><option value="all">All experiences</option><option value="ocean">Ocean</option><option value="heritage">Heritage</option><option value="nature">Nature</option><option value="wildlife">Wildlife</option><option value="coastal">Other coastal experiences</option></select></label><label>Sort by price<select value={sort} onChange={e=>setSort(e.target.value)}><option value="featured">Featured</option><option value="low">Price: low to high</option><option value="high">Price: high to low</option></select></label><button onClick={reset}>Reset filters</button></div>
      {!loading && !error && <><p role="status" className="coast-count">{filtered.length} {filtered.length === 1 ? 'experience' : 'experiences'}</p>{filtered.length ? <ExperienceGallery safaris={filtered} grouped={sort === 'featured'} /> : <div className="coast-empty"><h2>No matching experiences</h2><p>Try another search or reset your filters.</p><button onClick={reset}>Show all experiences</button></div>}</>}
      </>}
      {bookingSafari && <BookingRequest key={bookingSafari.id} safari={bookingSafari} onClose={()=>{setBookingSafari(null); requestAnimationFrame(()=>document.querySelector('.detail-request-button')?.focus())}} />}
      {sandboxEnabled && <PaymentCheckout key={checkoutSafari?.id || 'resume'} safari={checkoutSafari} onClose={()=>setCheckoutSafari(null)} />}
    </section>
  </main><SiteFooter /></>
}
