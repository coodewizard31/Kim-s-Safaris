import { lazy, Suspense, useEffect } from 'react'
import './App.css'
import './CustomerForms.css'
import './Coastal.css'
import './CoastalRefinements.css'
import './AdminRequests.css'
import './AdminWorkspace.css'
import Contact from './Contact.jsx'
import Home from './Home.jsx'
import OurStory from './OurStory.jsx'
import SiteHeader from './SiteHeader.jsx'
import ThemeToggle from './ThemeToggle.jsx'
import Transport from './Transport.jsx'
import PaymentCheckout from './PaymentCheckout.jsx'
import { paymentTestingEnabled } from './lib/paymentMode.js'

const AdminLogin = lazy(() => import('./AdminLogin.jsx'))
const pageTitles = {
  '/': 'Kim’s Safaris | Safari Experiences & Transport Enquiries',
  '/our-story': 'Our Story | Kim’s Safaris',
  '/experiences': 'Coastal Experiences | Kim’s Safaris',
  '/experience': 'Experience | Kim’s Safaris',
  '/transport': 'Transfers & Vehicle Hire | Kim’s Safaris',
  '/contact': 'Contact Us | Kim’s Safaris',
  '/admin': 'Administrator Sign-in | Kim’s Safaris',
}

function App() {
  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  const title = pageTitles[path] ?? (path === '/payment' ? 'Payment Request | Kim’s Safaris' : 'Page Unavailable | Kim’s Safaris')

  useEffect(() => {
    document.title = title
    if (Object.hasOwn(pageTitles, path) && path !== '/admin') return
    if (document.head.querySelector('meta[name="robots"]')) return
    const robots = document.createElement('meta')
    robots.name = 'robots'
    robots.content = 'noindex'
    document.head.append(robots)
    return () => robots.remove()
  }, [path, title])

  let page
  switch (path) {
    case '/': page = <Home />; break
    case '/our-story': page = <OurStory />; break
    case '/experiences': page = <Home catalogue />; break
    case '/experience': page = <Home detail />; break
    case '/transport': page = <Transport />; break
    case '/contact': page = <Contact />; break
    case '/payment':
      if (paymentTestingEnabled) {
        page = <><SiteHeader /><main id="main-content"><PaymentCheckout /></main></>
        break
      }
      page = <main><h1>Payments are unavailable</h1><a href="/">Return home</a></main>
      break
    case '/admin':
      page = <Suspense fallback={<main><p role="status">Loading administrator sign-in…</p></main>}><AdminLogin /></Suspense>
      break
    default:
      page = <><SiteHeader /><main id="main-content" className="contact-page" tabIndex={-1}>
        <h1>Page unavailable</h1>
        <p><a href="/">Return to Kim’s Safaris</a></p>
      </main></>
  }

  return <><ThemeToggle />{page}</>
}

export default App
