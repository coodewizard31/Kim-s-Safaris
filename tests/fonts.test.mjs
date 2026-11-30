import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile, stat } from 'node:fs/promises'

test('referenced WOFF2 fonts are valid containers and smaller than preserved originals', async () => {
  const css = await readFile(new URL('../src/index.css', import.meta.url), 'utf8')
  for (const name of ['Montserrat-Variable', 'Poppins-Bold', 'Poppins-SemiBold']) {
    const file = new URL(`../public/fonts/${name}.woff2`, import.meta.url)
    const data = await readFile(file)
    assert.equal(data.subarray(0, 4).toString(), 'wOF2')
    assert.ok(data.length < (await stat(new URL(`../public/fonts/${name}.ttf`, import.meta.url))).size)
    assert.ok(css.includes(`/fonts/${name}.woff2`))
  }
})
