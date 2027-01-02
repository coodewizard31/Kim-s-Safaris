export const publicPages = {
  '/': { title: 'Kim’s Safaris | Safari Experiences & Transport Enquiries', description: 'Explore wildlife safaris and coastal experiences. Send a booking request to Kim’s Safaris or ask for a transport quote.' },
  '/our-story': { title: 'Our Story | Kim’s Safaris', description: 'Meet Kim’s personal approach to coastal experiences and transport. Plan your dates, group and pickup arrangements together.' },
  '/experiences': { title: 'Coastal Experiences | Kim’s Safaris', description: 'Browse coastal experiences, compare published prices and request a trip with Kim.' },
  '/experience': { title: 'Experience | Kim’s Safaris', description: 'Explore an experience and request availability and pickup arrangements from Kim.' },
  '/transport': { title: 'Transfers & Vehicle Hire | Kim’s Safaris', description: 'Request a quote for transfers and car hire around Watamu and Malindi. Share your route, dates and passenger details with Kim’s Safaris.' },
  '/contact': { title: 'Contact Us | Kim’s Safaris', description: 'Contact Kim’s Safaris in Watamu about safari booking requests, transport enquiries and your existing request reference.' },
}

export function siteOrigin(value = 'https://kimsafaris.com') {
  const url = new URL(value)
  if (url.protocol !== 'https:' || url.username || url.password || url.port || url.pathname !== '/' || url.search || url.hash) {
    throw new Error('PUBLIC_SITE_ORIGIN must be an HTTPS origin without credentials, a path, query or fragment.')
  }
  return url.origin
}

const escape = value => value.replaceAll('&', '&amp;').replaceAll('"', '&quot;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')

export function pageHtml(html, path, origin, indexing) {
  const page = publicPages[path]
  const title = page?.title ?? (path === '/payment' ? 'Payment Request | Kim’s Safaris' : 'Administrator Sign-in | Kim’s Safaris')
  const base = html.replace(/<title>.*?<\/title>/s, '').replace(/<meta\s+name="description"[^>]*>/g, '')
  const tags = [`<title>${escape(title)}</title>`, `<meta name="robots" content="${page && path !== '/experience' && indexing ? 'index,follow' : 'noindex,nofollow'}">`]
  if (path === '/payment') tags.push('<meta name="referrer" content="no-referrer">')
  if (page && path !== '/experience') {
    const url = origin + (path === '/' ? '/' : path)
    tags.push(`<meta name="description" content="${escape(page.description)}">`, `<link rel="canonical" href="${url}">`,
      '<meta property="og:type" content="website">', '<meta property="og:site_name" content="Kim’s Safaris">',
      `<meta property="og:title" content="${escape(title)}">`, `<meta property="og:description" content="${escape(page.description)}">`,
      `<meta property="og:url" content="${url}">`, `<meta property="og:image" content="${origin}/images/safari-hero.webp">`,
      '<meta name="twitter:card" content="summary_large_image">',
      `<meta name="twitter:title" content="${escape(title)}">`, `<meta name="twitter:description" content="${escape(page.description)}">`,
      `<meta name="twitter:image" content="${origin}/images/safari-hero.webp">`)
  }
  return base.replace('</head>', tags.join('\n    ') + '\n  </head>')
}

export function releasePages({ origin = 'https://kimsafaris.com', indexing = false } = {}) {
  origin = siteOrigin(origin)
  return {
    name: 'kims-release-pages',
    enforce: 'post',
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        const path = request.url?.split('?')[0].replace(/\/$/, '') || '/'
        if (path !== '/' && (Object.hasOwn(publicPages, path) || ['/admin', '/payment'].includes(path))) request.url = '/index.html'
        next()
      })
    },
    configurePreviewServer(server) {
      server.middlewares.use((request, response, next) => {
        const path = request.url?.split('?')[0].replace(/\/$/, '') || '/'
        if (path !== '/' && (Object.hasOwn(publicPages, path) || ['/admin', '/payment'].includes(path))) request.url = path + '/index.html'
        next()
      })
    },
    generateBundle: {
      order: 'post',
      handler(options, bundle) {
        const html = bundle['index.html']?.source
        if (typeof html !== 'string') throw new Error('Missing HTML build entry.')
        for (const path of Object.keys(publicPages).concat('/admin', '/payment')) {
          const source = pageHtml(html, path, origin, indexing)
          if (path === '/') bundle['index.html'].source = source
          else this.emitFile({ type: 'asset', fileName: path.slice(1) + '/index.html', source })
        }
        this.emitFile({ type: 'asset', fileName: 'sitemap.xml', source: '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + Object.keys(publicPages).filter(path => path !== '/experience').map(path => `<url><loc>${origin}${path === '/' ? '/' : path}</loc></url>`).join('') + '</urlset>\n' })
        this.emitFile({ type: 'asset', fileName: 'robots.txt', source: indexing
          ? `User-agent: *\nDisallow: /admin\nDisallow: /payment\nDisallow: /api/\nSitemap: ${origin}/sitemap.xml\n`
          : 'User-agent: *\nDisallow: /\n' })
      },
    },
  }
}
