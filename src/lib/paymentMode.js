// Hosted checkout is restricted to an explicitly designated staging build.
export const paymentTestingEnabled = import.meta.env.VITE_ENABLE_PAYMENT_SANDBOX === 'true' &&
  (import.meta.env.DEV || import.meta.env.VITE_PAYMENTS_ENVIRONMENT === 'staging')
