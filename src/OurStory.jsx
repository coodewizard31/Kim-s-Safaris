import SiteHeader from './SiteHeader.jsx'
import SiteFooter from './SiteFooter.jsx'
import TripRequest from './TripRequest.jsx'
import useExperiences from './lib/useExperiences.js'

export default function OurStory() {
  const { safaris, loading, error, retry } = useExperiences()
  return <><SiteHeader /><main id="main-content" className="coast-main our-story-page" tabIndex={-1}>
    <section className="coast-section story-page-hero" aria-labelledby="our-story-title">
      <div><p className="coast-eyebrow">Our story</p><h1 id="our-story-title">Your coast,<br />with Kim.</h1>
        <p className="story-page-intro">Tell Kim what you would like to see. Plan the day together.</p>
        <p>Kim’s Safaris brings together coastal experiences and transport, with Kim coordinating the arrangements around your dates, group and pickup location.</p>
        <div className="coast-actions"><a className="coast-button" href="#enquiry">Plan a trip with Kim</a><a href="/experiences">Explore experiences</a></div>
      </div>
      <figure><img src="/images/coastal/coastal-transfer.jpg" alt="Illustrative coastal journey, not a verified vehicle from Kim’s fleet" width="1376" height="768" fetchPriority="high" /><figcaption>Illustrative coastal imagery from our approved design.</figcaption></figure>
    </section>
    <section className="story-personal-section"><div className="coast-container story-personal-grid"><div><p className="coast-eyebrow">A personal approach</p><h2>Your plans.<br />A conversation with Kim.</h2></div><div>
      <p>A mangrove walk, a visit to a Swahili heritage site, or a day on the ocean. Start with what interests you, then share your travel date and how many people are coming.</p>
      <p>Kim arranges the experience and transport using his own vehicles. He coordinates the details with you, including pickup arrangements and the final quote.</p>
      <p>Pickup requests are welcome from any town along the Kenyan coast. Your exact location helps Kim confirm the route and any distance-related adjustment before booking.</p>
    </div></div></section>
    <section className="coast-section" aria-labelledby="story-experiences-title"><p className="coast-eyebrow">Days along the coast</p><h2 id="story-experiences-title">Choose what speaks to you</h2>
      <div className="story-interest-grid">
        <article><span className="coast-eyebrow">Nature</span><h3>Time by the creek</h3><p>Start with Mida Creek and its mangrove setting near Watamu.</p><a href="/experiences?interest=nature">View nature experiences</a></article>
        <article><span className="coast-eyebrow">Heritage</span><h3>Stories in stone</h3><p>Consider Gedi Ruins or the Vasco da Gama Pillar for a coastal heritage outing.</p><a href="/experiences?interest=heritage">View heritage experiences</a></article>
        <article><span className="coast-eyebrow">Ocean</span><h3>A day on the water</h3><p>Ask Kim about Safari Blue and the arrangements available for your date.</p><a href="/experiences?interest=ocean">View ocean experiences</a></article>
      </div>
    </section>
    <section className="home-transfer-strip"><div className="coast-container"><div><h2>Transport is part of the plan</h2><p>Need an airport or hotel transfer? Share your route, timing and group size with Kim.</p></div><a className="coast-button" href="/transport">Request a transfer</a></div></section>
    <TripRequest experiences={safaris} loading={loading} error={error} retry={retry} />
  </main><SiteFooter /></>
}
