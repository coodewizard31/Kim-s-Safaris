import test from 'node:test'
import assert from 'node:assert/strict'
import { pageHtml, siteOrigin } from '../build/release-pages.mjs'

test('public metadata uses the approved origin and admin pages stay private', () => {
  const template = '<head><title>Old</title><meta name="description" content="Old"></head>'
  const publicHtml = pageHtml(template, '/transport', siteOrigin(), true)
  assert.match(publicHtml, /rel="canonical" href="https:\/\/kimsafaris.com\/transport"/)
  assert.match(publicHtml, /property="og:url" content="https:\/\/kimsafaris.com\/transport"/)
  assert.match(publicHtml, /content="index,follow"/)
  assert.doesNotMatch(publicHtml, /Old/)
  const admin = pageHtml(template, '/admin', siteOrigin(), true)
  assert.match(admin, /noindex,nofollow/)
  assert.doesNotMatch(admin, /canonical|og:url/)
  assert.match(pageHtml(template, '/', siteOrigin(), false), /noindex,nofollow/)
})

test('build metadata rejects unsafe or ambiguous origin configuration', () => {
  for (const value of ['http://kimsafaris.com', 'https://name:secret@kimsafaris.com', 'https://kimsafaris.com/path', 'https://kimsafaris.com?x=1', 'https://kimsafaris.com#x']) {
    assert.throws(() => siteOrigin(value))
  }
})
