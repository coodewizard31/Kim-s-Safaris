# Paystack staging implementation

## Hosted staging database checkpoint, 14 December 2026

The consolidated migration `20261214102411_paystack_staging_checkout_quotes_permissions` is already applied to staging project `kxfzxxqpqvcyhtoqfiur`. Do not run legacy migration 003 or migration 007 on this staging database. The older migration sequence below is retained as planning history and is superseded for this release.

The staging application backup and restore passed, followed by all ten operator-run pooler/TLS and rolled-back runtime write checks. Production remains unchanged. The consolidated reviewed SQL, rollback and rehearsal evidence are retained in the security lab package under `work/security-lab/paystack-db` in the accompanying Codex workspace. No application rows were committed by the runtime check. Actual Paystack test payment and webhook delivery checks remain pending.

Production payments remain disabled. This implementation rejects live Paystack keys and live mode.

## Scope

- Immediate listed-price booking: the backend snapshots the current price and multiplies per-person prices by guest count. Customer reviews the saved total before initiating payment. Booking stays pending until Kim coordinates final arrangements. Payment status is independent.
- Quote-first: a normal booking request receives an administrator-approved KES total and scope. `/payments/quotes/{booking_id}` records the issuing administrator and database timestamp, returns a private payment link and rejects changes to the agreed amount/scope. Retrying identical details recovers the same link.
- Paystack hosted checkout keeps card data out of this application. Verification checks test domain, reference, exact minor-unit amount and currency. Signed notifications trigger independent provider verification. A return URL alone never proves payment.
- Duplicate bookings, checkout attempts and notifications retain existing locks and immutable references. Ambiguous initialization failures block new checkout creation and support verification by saved reference.
- Quotes record an immutable approval event in `payment_quotes`. Runtime access is SELECT/INSERT only. No automated customer email or SMS is sent.

## Staging configuration

Existing services, verified by read-only Render discovery:

- API: `srv-dc6megu8bjmc738fnfh0`, https://kims-safaris-staging-api.onrender.com
- Frontend: `srv-dc6mf461egvs73fji5h0`, https://kims-safaris-staging-website.onrender.com
- Supabase staging project: `kxfzxxqpqvcyhtoqfiur` (must verify current connection identity before migrations).

API additions only on staging:

```dotenv
PAYMENTS_ENABLED=true
PAYMENTS_SANDBOX_AUTHORIZED=true
PAYMENTS_MODE=sandbox
PAYMENTS_PROVIDER=paystack
PAYMENTS_ENVIRONMENT=staging
PAYSTACK_SECRET_KEY=<private test secret>
PAYSTACK_ACCESS_SECRET=<private random secret, at least 32 characters>
PAYSTACK_WEBHOOK_SECRET=<private whsec signing secret when configured>
PAYMENT_RETURN_URL=https://kims-safaris-staging-website.onrender.com/payment
```

Never rotate the access secret casually: saved retry access and quote-link recovery depend on it.
If a signing secret is configured, timestamped Paystack-Signature verification is mandatory. If absent, legacy X-Paystack-Signature verification uses the test API secret. Confirm the actual account delivery format before external testing.

Frontend additions only on staging:

```dotenv
VITE_ENABLE_PAYMENT_SANDBOX=true
VITE_PAYMENTS_ENVIRONMENT=staging
PUBLIC_SITE_ORIGIN=https://kims-safaris-staging-website.onrender.com
VITE_API_ORIGIN=https://kims-safaris-staging-api.onrender.com
SITE_INDEXING_ENABLED=false
```

Keep the existing staging Supabase public settings. Never put backend secrets in VITE variables. The Render build check rejects payment enablement unless both frontend and API are the designated staging origins. Backend additionally checks staging mode and its Render service ID when present.

## Deployment order, not yet executed

1. Keep hosted flags disabled. Review the complete diff on `feat/paystack-staging`.
2. Confirm staging runtime connects only to the staging Supabase project with TLS hostname verification. Inspect schema, policies, effective grants, owner and creator defaults using metadata only. Do not assume old local migration 004 matches hosted hardening.
3. Back up and rehearse restore of staging application metadata. Inventory existing checkout records and provider identities. Legacy records must retain their existing provider and references.
4. Review migration 003 if `payment_checkouts` is absent. Its historic security setup alone is insufficient for today's Supabase ACL expectations: explicitly verify service_role, anon, authenticated and PUBLIC cannot access the new table or sequences. Confirm ownership stays with the migration/owner role.
5. Review/apply new migration 007 for `payment_quotes`, using the migration/owner connection, not runtime. No existing prices, bookings or payment flags change. Verify runtime SELECT/INSERT only, browser/service roles denied and RLS enabled.
6. Review narrowly scoped runtime payment INSERT/UPDATE and checkout SELECT/INSERT/UPDATE policies and sequence usage. Current runtime may still have payments SELECT only. Do not reapply broad migration 004 or grant owner membership to bypass failures. Preserve payment DELETE/TRUNCATE denials and audit append-only restrictions.
7. Commit and push only the separate staging branch after review. Point staging services to that branch with automatic deployment disabled. Do not change production branches or services.
8. Privately import test settings on staging API, preserve existing database/auth/TLS settings. Set staging frontend flags and rebuild. Confirm /payment SPA rewrite works and page stays noindex.
9. Configure the Paystack TEST webhook URL as `https://kims-safaris-staging-api.onrender.com/payments/webhook/paystack`. Do not add /api: that prefix belongs to the frontend proxy. Keep callback URL as the staging /payment route.
10. Rehearse synthetic M-Pesa and card payments using Paystack test details. Verify actual account channels, received signatures, amount/reference/domain matching, repeated notifications, interrupted return, cold start, timeouts and status recovery. Test both quote links and immediate booking. Do not use real card numbers or send real money.
11. Verify separate staging administrators have equivalent access and quote approval history identifies the correct issuer/time. Verify anonymous and nonadmin quote creation is denied and direct Data API access remains denied.
12. Refunds, reversals, chargebacks, payout reconciliation, production migration and live mode remain separate work. Do not call this production-ready until these paths and business cancellation/refund terms are reviewed.

## Rollback

- Disable staging PAYMENTS_ENABLED and PAYMENTS_SANDBOX_AUTHORIZED and turn off frontend VITE_ENABLE_PAYMENT_SANDBOX, then redeploy staging.
- Keep checkout/payment/quote records. Never remove uncertain-attempt markers to force another payment.
- Roll back code to the recorded staging deploy if required. No production rollback is involved.
- Migration 007 refuses downgrade when quote history exists. Preserve populated tables. Empty-table downgrade requires an owner transaction and review.
- Removing NOLOGIN alone does not drain Supabase pooler sessions. Do not rely on it for incident containment.

## Validation commands

```sh
cd /Users/cate/Kim-s-Safaris/backend
KIMS_LOCAL_PG_URL=postgresql+psycopg://cate@127.0.0.1:5432/postgres .venv/bin/python -m unittest discover -s tests
cd /Users/cate/Kim-s-Safaris
npm run lint
npm test
npm run build
npm run test:e2e
npx playwright test --config playwright.paystack.config.mjs
```

The PostgreSQL harness creates and removes its own disposable local databases and roles. Browser fixtures contain synthetic authentication and must never be deployed. Neither mocked provider tests nor local browser tests prove real Paystack delivery or settlement.

References: https://paystack.com/docs/api/transaction/ and https://paystack.com/docs/payments/webhooks/ (reviewed during implementation).

## Local checkpoint

Implemented on local branch `feat/paystack-staging`; no commit, push, hosted migration or deployment executed. The backend regression suite passed 129 tests using disposable local PostgreSQL, including the new Paystack tests. Frontend unit checks passed 28 tests; lint and the normal build passed. The four new Paystack browser checks passed on desktop/mobile with synthetic responses. Real Paystack test credentials and hosted end-to-end validation remain pending.

The existing browser regression suite subsequently passed all 20 checks on desktop/mobile. Four payment-specific tests are deliberately skipped by that disabled-payment fixture and passed separately under the payment fixture.
