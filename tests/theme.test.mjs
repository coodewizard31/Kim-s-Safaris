import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { test } from 'node:test'
import vm from 'node:vm'
import { applyTheme, readThemePreference, resolveTheme, saveThemePreference, themeStorageKey } from '../src/lib/theme.js'

const initScript = await readFile(new URL('../public/theme-init.js', import.meta.url), 'utf8')

test('device preference supplies the default and explicit choice takes precedence', () => {
  assert.equal(resolveTheme('system', true), 'dark')
  assert.equal(resolveTheme('system', false), 'light')
  assert.equal(resolveTheme('light', true), 'light')
  assert.equal(resolveTheme('dark', false), 'dark')
  assert.equal(readThemePreference({ getItem: () => null }), 'system')
  assert.equal(readThemePreference({ getItem: () => 'invalid' }), 'system')
})

test('saved choice survives navigation and choosing device theme clears the override', () => {
  const values = new Map()
  const storage = { getItem: (key) => values.get(key), setItem: (key, value) => values.set(key, value), removeItem: (key) => values.delete(key) }
  saveThemePreference(storage, 'dark')
  assert.equal(values.get(themeStorageKey), 'dark')
  assert.equal(readThemePreference(storage), 'dark')
  saveThemePreference(storage, 'light')
  assert.equal(readThemePreference(storage), 'light')
  saveThemePreference(storage, 'system')
  assert.equal(readThemePreference(storage), 'system')
  const root = { dataset: {}, style: {} }
  applyTheme('system', true, root)
  assert.equal(root.dataset.theme, 'dark')
  assert.equal(root.style.colorScheme, 'dark')
})

test('storage restrictions do not stop rendering or applying an appearance', () => {
  const denied = () => { throw new Error('Storage unavailable') }
  assert.equal(readThemePreference({ getItem: denied }), 'system')
  assert.doesNotThrow(() => saveThemePreference({ setItem: denied }, 'dark'))
  assert.doesNotThrow(() => saveThemePreference({ removeItem: denied }, 'system'))
})

test('early startup matches app preference before first render, including blocked storage', () => {
  for (const preference of ['dark', 'light', null, 'invalid', 'blocked']) {
    for (const prefersDark of [true, false]) {
      const root = { dataset: {}, style: {} }
      const storage = { getItem: () => preference }
      const context = {
        document: { documentElement: root },
        window: { matchMedia: () => ({ matches: prefersDark }) },
      }
      if (preference === 'blocked') Object.defineProperty(context, 'localStorage', { get: () => { throw new Error('Denied') } })
      else context.localStorage = storage
      vm.runInNewContext(initScript, context)
      const expected = resolveTheme(preference === 'blocked' ? 'system' : readThemePreference(storage), prefersDark)
      assert.equal(root.dataset.theme, expected)
      assert.equal(root.style.colorScheme, expected)
    }
  }
})
