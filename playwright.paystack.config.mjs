import base from './playwright.config.mjs'
export default { ...base, testMatch: 'paystack.spec.mjs', webServer: [base.webServer[0], {
  ...base.webServer[1], command: 'npx vite build --config tests/vite.paystack-fixture.config.js && npx vite preview --config tests/vite.paystack-fixture.config.js',
}] }
