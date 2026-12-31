import { readFile, readdir, access } from 'node:fs/promises'
import { resolve } from 'node:path'

const directory = resolve(process.argv[2] || 'dist')
for (const path of ['index.html', 'transport/index.html', 'our-story/index.html', 'contact/index.html', 'admin/index.html', 'robots.txt', 'sitemap.xml']) {
  await access(resolve(directory, path))
}
for (const path of ['index.html', 'transport/index.html', 'our-story/index.html', 'contact/index.html', 'admin/index.html']) {
  const html = await readFile(resolve(directory, path), 'utf8')
  for (const [, asset] of html.matchAll(/(?:src|href)="(\/assets\/[^"?#]+)"/g)) await access(resolve(directory, asset.slice(1)))
  if (path.startsWith('admin/') && (!html.includes('noindex,nofollow') || html.includes('rel="canonical"'))) {
    throw new Error('Administrator metadata is not private.')
  }
}
for (const name of await readdir(resolve(directory, 'assets'))) {
  if (!name.endsWith('.js')) continue
  const source = await readFile(resolve(directory, 'assets', name), 'utf8')
  if (source.includes('fixture-password') || source.includes('fixture-admin')) throw new Error('Test authentication entered the release build.')
  if (source.includes('Book in sandbox')) throw new Error('Customer sandbox controls entered the release build.')
}
console.log('Release pages, linked assets, private admin metadata and disabled sandbox controls verified.')
