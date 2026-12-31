export default function SiteHeader({ transport = false, contact = false }) {
  return <>
    <a className="skip-link" href="#main-content">Skip to main content</a>
    <header className="site-header">
      <a className="site-brand" href="/">Kim’s Safaris</a>
      <nav className="site-nav" aria-label="Main navigation">
        <a href="/" aria-current={!transport && !contact && window.location.pathname === '/' ? 'page' : undefined}>Home</a>
        <a href="/experiences">Explore Experiences</a>
        <a href="/transport" aria-current={transport ? 'page' : undefined}>Transfers & Transport</a>
        <a href="/contact" aria-current={contact ? 'page' : undefined}>Contact Us</a>
      </nav>
    </header>
  </>
}
