import { useState } from 'react'
import SiteHeader from './SiteHeader.jsx'
import SiteFooter from './SiteFooter.jsx'
import ExperiencePages from './ExperiencePages.jsx'
import ExperienceCard from './ExperienceCard.jsx'
import BookingRequest from './BookingRequest.jsx'
import useExperiences from './lib/useExperiences.js'
import { editorial } from './lib/experienceEditorial.js'
import { coastalHero } from './lib/experienceImage.js'

export default function Home({catalogue=false,detail=false}) {
  if(catalogue || detail) return <ExperiencePages catalogue={catalogue} detail={detail} />
  return <EditorialHome />
}
function EditorialHome() {
  const {safaris,loading,error,retry}=useExperiences()
  const [interest,setInterest]=useState('all')
  const [booking,setBooking]=useState(null)
  const [formKey,setFormKey]=useState(0)
  const ordered=[...safaris].sort((a,b)=>editorial(a).rank-editorial(b).rank)
  return <><SiteHeader /><main id="main-content" className="coast-main stitch-home" tabIndex={-1}>
    <section className="home-hero-section"><div className="coast-container coast-hero">
      <div className="hero-copy"><p className="coast-eyebrow">Watamu · Malindi · Kilifi</p><h1>The coast,<br />your way.</h1><p>Mangrove creeks, Swahili history and days on the ocean. Explore Kenya’s coast with transport arranged by Kim.</p><div className="coast-actions"><a className="coast-button primary" href="#experiences">Explore experiences</a><a className="coast-button outline" href="#enquiry">Plan my trip</a></div></div>
      <figure className="coast-hero-photo"><img src={coastalHero.src} alt={coastalHero.alt} width="1376" height="768" fetchPriority="high" /></figure>
    </div><form className="coast-container home-finder" action="/experiences"><label>Where are you staying?<select name="pickup"><option>Watamu</option><option>Malindi</option><option>Kilifi</option><option>Somewhere else</option></select></label><label>What sounds like your day?<select name="interest" value={interest} onChange={e=>setInterest(e.target.value)}><option value="all">Help me choose</option><option value="ocean">Ocean</option><option value="heritage">Heritage</option><option value="nature">Nature</option></select></label><button className="coast-button" type="submit">Find my day out</button></form></section>
    <section id="experiences" className="coast-section coast-container"><div className="section-heading"><div><p className="coast-eyebrow">Featured experiences</p><h2>Days out along the coast</h2></div><p className="inclusion-label">Transport and entry included</p></div>
      {loading && <p role="status">Loading experiences…</p>}
      {error && <div role="alert"><p>{error}</p><button onClick={retry}>Retry experiences</button><a href="/contact">Contact Kim</a></div>}
      {!loading && !error && (ordered.length ? <><div className="featured-grid">{ordered.slice(0,3).map(s=><ExperienceCard key={s.id} safari={s} featured />)}</div>{ordered.length>3 && <div className="more-experiences"><h3>More coastal experiences</h3><div className="more-grid">{ordered.slice(3,7).map(s=><ExperienceCard key={s.id} safari={s} compact />)}</div></div>}<a className="all-experiences" href="/experiences">Explore all experiences</a></> : <p>No published experiences are available yet. <a href="/contact">Plan a trip with Kim</a>.</p>)}
    </section>
    <section id="destinations" className="destination-section"><div className="coast-container destination-grid"><div><p className="coast-eyebrow">Core destinations</p><h2>Three coastal towns, one local route</h2><p>Whether you are staying in Kilifi, Watamu or Malindi, share your pickup location so Kim can confirm arrangements.</p></div><div className="destination-map"><svg viewBox="0 0 600 120" role="img" aria-label="Illustrated coastal route connecting Kilifi, Watamu and Malindi"><path d="M50 75Q180 35 300 60T550 45" fill="none" stroke="currentColor" strokeWidth="2" strokeDasharray="6 6"/><circle cx="50" cy="75" r="8"/><circle cx="300" cy="60" r="10" fill="#c84a35"/><circle cx="550" cy="45" r="8"/></svg><div>{[['Kilifi','Quiet creek waters and coastal ridges.'],['Watamu','Mida Creek, Gedi Ruins and ocean outings.'],['Malindi','Swahili heritage sites and inland canyon trips.']].map(([town,copy])=><div key={town}><h3>{town}</h3><p>{copy}</p></div>)}</div></div></div></section>
    <section id="story" className="coast-section coast-container story-grid"><figure><img src="/images/coastal/coastal-transfer.jpg" alt="Illustrative coastal transport image, not a verified vehicle from Kim’s fleet" width="1376" height="768" loading="lazy" /></figure><div><p className="coast-eyebrow">Our story</p><h2>Your coast, with Kim</h2><p>Kim’s Safaris arranges coastal days out across Watamu, Malindi and Kilifi using our own transport. Share your pickup location so Kim can confirm arrangements, planned around your dates and group size with clear per-person rates.</p><a href="#enquiry">Request this experience</a></div></section>
    <section id="transfers" className="home-transfer-strip"><div className="coast-container"><div><h2>From arrival to adventure</h2><p>Need an airport or hotel transfer between Kilifi, Watamu and Malindi? Request a transfer alongside your trip plan.</p></div><a className="coast-button" href="/transport">Request a transfer</a></div></section>
    <section className="coast-section coast-container"><p className="coast-eyebrow">How it works</p><h2>Three simple steps</h2><div className="steps-grid">{[['Choose an experience','Pick from our coastal days out or ask for a tailored route.'],['Share dates and group','Tell us where you are staying and how many people are travelling.'],['Receive trip details','Kim replies personally with pickup timing and your full trip plan.']].map(([title,copy],i)=><div key={title}><p className="coast-eyebrow">Step {i+1}</p><h3>{title}</h3><p>{copy}</p></div>)}</div></section>
    <section id="enquiry" className="home-enquiry coast-section"><p className="coast-eyebrow">Trip request</p><h2>Plan my trip</h2><p>Send your dates and preferred experiences. We reply with availability and a clear quote in KES.</p>{ordered.length>0 ? <BookingRequest key={formKey} safari={booking || ordered[0]} experiences={ordered} onExperienceChange={setBooking} focusOnMount={false} onClose={()=>{setBooking(null);setFormKey(key=>key+1)}} /> : <p>{loading ? 'Loading experiences…' : 'Choose a published experience once available, or '} {!loading && <a href="/contact">contact Kim to plan your trip</a>}.</p>}</section>
  </main><SiteFooter /></>
}
