// Local browser fixture only. NEVER deploy dist-e2e.
import { mergeConfig } from 'vite'
import base from './vite.admin-fixture.config.js'
export default mergeConfig(base, { define: {
  'import.meta.env.VITE_ENABLE_PAYMENT_SANDBOX': JSON.stringify('true'),
  'import.meta.env.VITE_PAYMENTS_ENVIRONMENT': JSON.stringify('staging'),
} })
