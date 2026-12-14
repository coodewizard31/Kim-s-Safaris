> Historical IntaSend sandbox review. For the new Paystack staging flow, configuration and release gates, see [Paystack staging](../docs/paystack-staging.md). Production payments remain disabled.

# Step 04 payment integration review

## What works

A public experience now offers a sandbox booking form. `POST /payments/bookings`
atomically saves a pending booking, an immutable server-calculated amount in
`payments`, and a private checkout record. Per-person and per-person-sharing prices
multiply by guests; per-group prices do not. Unknown bases, unsupported currencies,
hidden experiences, invalid dates and invalid prices fail closed. This is a full
listed-price quotation, not a deposit, room allocation, or inventory reservation.

Existing `/bookings/` and vehicle enquiry APIs are unchanged. Existing bookings do
not automatically acquire payment access. No guessable booking-ID payment lookup
or email-only access was introduced.

The customer keeps a random access token in sessionStorage. Only its SHA-256 hash
is stored in the database. The token travels in the Authorization header, never in
redirect URLs. Closing the tab or clearing storage removes customer access. A secure
email recovery/link-delivery flow is outside this step. Preserve the tab during review.

`POST /payments/checkout` requires administrator booking status `confirmed` and a
future/current travel date. Booking status retains the existing Step 03 vocabulary;
`confirmed` is the operator approval gate here, not evidence of payment. Payment
status stays separate and callbacks never confirm/reopen/cancel a booking.

IntaSend sandbox hosted checkout offers account-enabled M-Pesa and card methods.
The server fixes the provider host and accepts only test keys. Hosted card fields
never enter this application. Checkout URLs are restricted to the sandbox host.
Outbound redirects are disabled to prevent forwarding provider credentials.
The application never interprets redirect query parameters as payment evidence.

Stable, unique provider references and PostgreSQL row locks reuse the same checkout
on double-clicks, retries and ambiguous timeouts. Reopening the same provider page
is supported. There is one verified invoice per checkout: a different invoice is
rejected for review, rather than risking crediting a second payment. Creating a new
charge/invoice after terminal failure or checkout expiry is deliberately not automatic.
Such a case needs operator reconciliation/provider validation before extending retries.

The webhook requires a configured secret challenge and independently fetches the
invoice from the provider. Invoice ID, application reference, exact amount and
currency must all match. Only provider COMPLETE becomes paid. PARTIAL, RETRY,
PENDING and PROCESSING remain unpaid/pending. Failed and cancelled states display
separately. Verified paid never downgrades on delayed events. Duplicate callbacks
are idempotent. Provider failures return retryable errors without marking paid.

`GET /payments/checkout` reads saved status. `POST /payments/checkout/refresh`
rechecks the stored invoice. Before the first valid webhook supplies an invoice ID,
refresh reads local state unless the attempt is uncertain, when it returns 409.
The authenticated recovery API also accepts an invoice ID as a lookup hint and
independently verifies it. The current browser has no invoice-entry form. Configure
webhook delivery/retries before external sandbox testing.

Administrators get a Payments tab with booking ID, provider, method, amount,
status and invoice reference. The existing administrator authentication protects
records. This screen is read-only. There is no client/admin “mark paid” shortcut.

## Manual M-Pesa and external dependencies

Prior supplied payment instructions used a shared Paybill and fixed account, with
Send Money as an alternative. They are not equivalent to authorised API access.
This implementation does not route funds to those identifiers, replace the fixed
account with a booking reference, display real payment destinations in sandbox,
or automatically reconcile manual transfers. No manual transfer is marked paid
from a customer receipt. An authorised statement/API reconciliation workflow and
merchant approval are still required for those channels.

IntaSend is a replaceable sandbox candidate, not a claim of merchant selection,
registration, onboarding or enabled international card processing. The sandbox
account's method availability, fees and settlement setup need merchant validation.
Phone prompts happen on the provider's hosted M-Pesa flow. No separate on-site
Daraja integration, real STK request, manual receipt workflow, refunds, settlement
reconciliation, chargebacks or emailed receipts was implemented.

Before any future live release: agree the provider and merchant legal registration,
authorised Paybill/phone access, onboarding/KYC, enabled card countries/currencies,
pricing/availability rules, fees, receipt and refund policies, secure access recovery,
callback monitoring/replay, operational limits and deployment security. Live mode
requires separate implementation and review; switching keys does not enable live.

## Required migration and configuration

Migrations are explicit and never run at startup. Verify using disposable local
databases. Required committed dependencies include customer/admin schema, audit
migration 002 and Step 06 authorization migration 004.

If Step 06 is already applied, call 003 upgrade(connection, backend_role), then 005
upgrade(connection, backend_role), with the same reviewed unprivileged runtime role.
Both use a caller-owned transaction. 003 grants checkout SELECT/INSERT/UPDATE and
sequence USAGE/SELECT with a role-specific RLS policy. 005 grants private counter
CRUD with its own policy. Existing Step 06 grants/policies are preserved. Omitting
backend_role is for owner fixtures or when Step 06 will be applied later to cover
the checkout table. Do not rerun Step 06 over existing policies.

003 CLI accepts SQLite or numeric loopback PostgreSQL without query options.
For an existing disposable LOCAL TEST database:

```sh
cd /Users/cate/Kim-s-Safaris/backend
.venv/bin/python migrations/003_payment_checkouts.py up --database-url postgresql+psycopg://cate@127.0.0.1/kims_safaris_test --backend-role reviewed_local_backend
```

Do not rerun up on existing tables. 003 down refuses any populated checkout history,
including pre-attempt rows, preserving idempotency keys and uncertain markers. Only
empty schemas support down/up. Disable payment entry points and retain populated
schemas instead of clearing rows to force rollback. 005 down removes temporary
counters only. Missing limiter storage fails closed. No production migration ran.

For later EXTERNAL SANDBOX testing, supply server environment variables through
your test process or secret manager, without committing values or editing .env:

- PAYMENTS_ENABLED=true
- PAYMENTS_SANDBOX_AUTHORIZED=true
- PAYMENTS_MODE=sandbox
- INTASEND_PUBLIC_KEY, beginning ISPubKey_test_
- INTASEND_SECRET_KEY, beginning ISSecretKey_test_
- INTASEND_WEBHOOK_CHALLENGE, random secret of at least 32 characters
- PAYMENT_RETURN_URL, your HTTPS frontend URL, without a token or fragment

Subscribe to collection_event in the sandbox dashboard. Configure your public HTTPS
backend callback `/payments/webhook/intasend`, or `/api/payments/webhook/intasend`
if your deployment gateway strips `/api`. Use the same challenge. Never publish
the local fixture. Missing settings leave checkout disabled with a clear message,
including payment booking creation. Ordinary booking requests still work.
No real credentials were read or tested.

## Exact local verification, no credentials or provider traffic

Terminal 1:

```sh
cd /Users/cate/Kim-s-Safaris/backend
.venv/bin/python tests/serve_payment_fixture.py
```

This starts loopback port 8013, an isolated in-memory database, mocked provider,
and mocked administrator authentication. Restarting clears all fixture records.

Terminal 2:

```sh
cd /Users/cate/Kim-s-Safaris
VITE_ENABLE_PAYMENT_SANDBOX=true npm run dev -- --config tests/vite.admin-fixture.config.js
```

1. Open http://127.0.0.1:5178/. Select “Book in sandbox” on Test Safari.
2. Enter a fictional name/email/phone, future travel date and 2 guests. Save.
   Expect KES 251.00, booking pending and payment pending. Keep this tab open.
3. Try Prepare or retry sandbox checkout. Expect an availability approval error.
4. Open http://127.0.0.1:5178/admin in a second tab. If prompted, use
   first-admin@example.test and fixture-password. Open Safari Bookings, view #1,
   choose Confirmed, Review status change, Confirm change. Check audit history.
5. Return to the customer tab. Prepare checkout. Expect confirmed booking and
   pending payment. Do NOT open the mock-only provider URL; it is not a real checkout.
6. Simulate a provider outcome in terminal 3:

```sh
curl --fail --silent -X POST http://127.0.0.1:8013/fixture/payments/1/outcome \
  -H 'Content-Type: application/json' \
  -d '{"state":"COMPLETE","provider":"M-PESA"}'
```

7. Check payment status in the customer tab. Expect paid and disabled checkout.
   In administrator Payments, refresh and verify booking #1, KES 251.00, M-PESA,
   paid and fixture-1. A page reload should preserve customer access in the same tab.
8. Send the same command with FAILED. Paid must stay paid. To test cards, restart
   the fixture, repeat the booking/approval/preparation steps, then send COMPLETE
   with provider CARD-PAYMENT. FAILED, CANCELED, PARTIAL and PROCESSING are also
   supported by this fixture endpoint. It calls the ordinary verification handler
   with mocked provider lookup. It is absent from the real application.
9. Stop both servers with Ctrl+C. The normal development configuration and auth
   remain unchanged. Never deploy the fixture config or fixture server.

Automated checks:

```sh
cd /Users/cate/Kim-s-Safaris/backend
.venv/bin/python -m unittest discover -s tests -v
cd /Users/cate/Kim-s-Safaris
node --test tests/admin-utils.test.mjs tests/theme.test.mjs
npm run lint
npm run build
git diff --check
```

## Results and verification boundary

43 backend tests and 10 frontend utility/theme tests passed. Lint/build passed.
Browser review passed the form, total, administrator approval/audit, preparation,
mocked M-Pesa callback, customer paid state and administrator Payments record.
Automated tests also verify card outcomes, failures, forgery rejection, tampered
amount/currency/reference, missing/live configuration, safe retries, price snapshots,
access isolation, atomic rollback and SQLite migration reversal/reapply.

PostgreSQL 18 local disposable database verification passed migration up/down/up,
RLS enablement and absence of browser/public table grants. The temporary database
was removed. No hosted database/auth calls or real payment requests occurred.
Provider credentials, merchant activation, external HTTPS callbacks and actual
provider sandbox checkout remain unverified. Mobile visual review and concurrency
load testing remain outstanding. Existing HTTPError ResourceWarnings occur in the
mocked auth tests; tests pass. No new dependency installation was needed.

## Sources checked

- https://developers.intasend.com/guides/collections/checkout/
- https://developers.intasend.com/guides/collections/overview/
- https://developers.intasend.com/guides/webhooks/
- https://supabase.com/docs/guides/api/securing-your-api

## Step 07: local payment security preparation

This work does not select IntaSend or authorize live payments. The existing adapter remains sandbox-only. Do not activate payments until provider, fees, deposit policy, deployment controls and security review are resolved.

### Server authorization

Every checkout route, including payment-booking creation, reads, refresh and webhook, fails closed unless `PAYMENTS_ENABLED=true`, `PAYMENTS_SANDBOX_AUTHORIZED=true`, `PAYMENTS_MODE=sandbox`, test-prefixed provider credentials, a challenge of at least 32 characters and an HTTPS return URL are configured on the backend. No settings or credentials were installed by Step 07. Existing ordinary booking/enquiry and admin routes retain their own behavior. `/payments/methods` reflects the backend gate.

### Idempotency and retry contract

The browser generates a cryptographically random UUID and retains it in session storage before booking submission. Clients must send a secret random 32–128 character ASCII `Idempotency-Key` and reuse it after uncertain responses. Treat the key as a booking access credential and exclude it from logs. Deliberately closing a saved booking generates a new identity for a separate booking, not a second attempt on the existing booking.

The database's existing unique `payment_checkouts.reference` stores SHA-256 of the key with a namespace prefix. PostgreSQL transaction advisory locking serializes simultaneous submissions before checking this unique reference. Booking, payment and checkout creation commit together. Matching replays return the existing quotation and token. Changed booking fields return 409. Original quotation values remain authoritative even if safari prices change. A deterministic HMAC access token permits replay without storing plaintext bearer tokens. It uses the existing test secret, so rotating that secret prevents key-based token recovery and returns 409. Previously issued bearer tokens still work. Idempotency records have no automatic expiry.

Checkout creation locks the checkout and booking rows, then commits an `ATTEMPT_STARTED` marker in the existing checkout URL field before provider I/O. Public responses never expose the marker as a URL. Concurrent callers receive either the saved checkout or 409 while the first request is in flight. Successful retries reuse the saved URL. A crash, timeout, malformed provider result or save failure after the marker leaves the attempt blocked instead of sending another potentially charge-capable request. A provider reference alone is not assumed to prove provider-side idempotency. PostgreSQL lock waits are bounded to three seconds, with contention/deadlock/serialization failures returned as retryable 409 responses.

There is no automatic new attempt for a failed, cancelled or ambiguous checkout. `POST /payments/checkout/refresh` accepts an optional JSON body `{"invoice_id":"provider-invoice-id"}` with the original bearer token. This is a lookup hint. The backend independently fetches status and requires matching invoice ID, immutable API reference, amount and currency. Successful reconciliation records the invoice, updates payment state and retains the durable marker if the original checkout URL is missing. `recovery_state` distinguishes `not_started`, `checkout_saved`, `awaiting_invoice` and `invoice_verified_no_url`. Paid status remains absorbing. No recovered invoice creates a new checkout or releases a blocked attempt, even when failed or cancelled. A refresh without an invoice returns 409 for uncertain attempts. Other fresh bookings still return their summary.

An authenticated documented callback also reconciles the same attempt. Unknown invoice IDs, lookup failure, malformed results or mismatches leave financial state and the marker unchanged. There is no public reset, replacement-attempt or cancellation endpoint. A crash before the external request might leave a permanently blocked marker. Without a verified invoice, ask an operator to identify the invoice in the provider dashboard. If this is impossible, retain the block. Do not clear markers with SQL. The documented `unique_api_ref=true` returns an existing checkout, but this implementation does not rely on untested concurrency/retention guarantees to recreate an uncertain attempt.

### Input and callback controls

Guest counts require strict integers from 1 through 1000. Boolean, string, floating-point and container values return 422. Validation errors omit submitted input. Payment request bodies are bounded to 8192 actual bytes, including bodies without Content-Length. Malformed return URLs fail configuration checks.

Challenge comparison hashes UTF-8 bytes to fixed-length digests before `hmac.compare_digest`, avoiding its ASCII-string restriction. Malformed Unicode or field types produce controlled 4xx responses. The current adapter authenticates a challenge and independently verifies invoice identity, reference, amount and currency. It has no provider signature protocol. Arbitrary signature headers never replace challenge verification. The current IntaSend documentation specifies a secret challenge at the JSON top level, not a body signature or timestamp replay window. This implementation follows that contract and re-fetches provider status before applying state. Replays are handled through row locking, invoice binding and absorbing paid state. Do not invent signature headers. This confirms the existing adapter's documented scheme, not merchant setup or final provider selection. See https://developers.intasend.com/guides/webhooks/.

### Abuse limits and deployment constraints

Limits use database-clock 60-second windows and the server-observed client address. Forwarded headers are not trusted by this module. Checkout booking creation allows 10/minute, initiation and refresh share 30/minute, reads allow 60/minute, invalid challenges allow 30/minute, authenticated callbacks allow 120/minute per client/reference. Ingress budgets apply before JSON parsing: 600/minute for webhooks and 120/minute for other checkout routes. A fixed-window boundary allows two consecutive windows' allowances in a short interval.

`005_payment_rate_limits.py` adds a private limiter table with an expiry index. Apply only to isolated local databases during this review. No migration runs on application startup. A separately reviewed release must apply `upgrade(connection, backend_role)` with an existing unprivileged backend role. Step 06 is unchanged. The limiter's separate transaction persists counters despite endpoint rollback and worker restart. PostgreSQL advisory locking serializes admissions across workers and protects the 10,000-key cap. Each request deletes at most 200 expired keys. Counts saturate at limit+1. Rejected budgets return 429 and seconds until the next window. Missing schema, grants, storage, or lock timeout fail closed with 503. No process-local fallback exists. SQLite supports only isolated fixtures, not a supported multi-worker runtime.

The global admission lock prioritizes correctness at sandbox volume. It introduces contention and extra database connections. Lock waits are bounded to three seconds and statements to five. Add shared edge limits, trusted proxy configuration, server/proxy header limits, body-read timeouts and connection limits before exposure. Callback delivery compatibility and merchant settings still require authorized sandbox evidence.

### Local verification

From `backend`, run `.venv/bin/python -m unittest discover -s tests -v`. Tests use isolated SQLite and mocked provider/auth calls. PostgreSQL tests require an explicit `KIMS_LOCAL_PG_URL` accepted by the existing local-only guard. They create and remove disposable databases. Never supply production connection settings.

The new PostgreSQL suite submits six simultaneous booking requests, verifies one booking/payment/checkout, submits six simultaneous checkout initiations with a mocked adapter, and verifies only one provider invocation and successful URL reuse. A second test rejects concurrent changed-payload replays. These tests require a functioning local PostgreSQL server and are skipped without explicit opt-in.

Run `node --test tests/*.test.mjs`, `npm run lint`, and `npm run build` from the repository root. Do not run ad hoc database connection scripts against configured deployment databases.


### Step 07 continuation verification, 10 November 2026

The earlier skipped PostgreSQL work was executed using an existing local PostgreSQL 18.6 server at numeric loopback. New cluster initialization failed at `shmget(..., size=56)` with `Operation not permitted`; changing database settings would not fix this execution restriction. The existing server was neither restarted nor reconfigured. Tests created only uniquely named disposable databases and roles, then removed them. No production settings were loaded for test connections.

Final verification: 90 backend tests passed, zero failures, zero skips, including all 14 Step 06 authorization tests and 10 payment PostgreSQL tests. The payment-only subset contains 39 tests (29 SQLite/adapter tests and 10 PostgreSQL tests). Frontend: 14 passed, zero skipped. Lint, build and whitespace checks passed. Provider calls were mocked throughout. Separate spawned worker processes verified a shared 3-request budget. Tests also cover six-way booking/checkout concurrency, booking rollback and retry, marker commit failure before external I/O, URL-save failure after a provider response, uncertain invoice reconciliation, bounded cleanup/capacity, least-privilege limiter grants and lock-timeout recovery.

Open questions before merchant-connected testing: Is IntaSend the selected provider? Who controls the sandbox webhook challenge and HTTPS endpoint? How does the merchant locate an invoice when only the API reference survived? Does checkout reference deduplication cover simultaneous calls, expired checkout links and all retention periods? What documented procedure cancels every payable artifact before a replacement is allowed? What are the approved fees and deposit policy? This work adds no automatic replacement flow and no real provider tests.


### Commit dependency review

Required committed dependencies include customer phone validation, booking approval
and audit management, administrator authentication and allowlist, administrator data
hooks, customer privacy middleware and the existing payment schema. The test request
helper gains optional headers for payment idempotency. Customer sandbox controls
require both Vite development mode and VITE_ENABLE_PAYMENT_SANDBOX=true. Production
builds hide those controls. Backend gates apply independently.

The isolated review runs payment PostgreSQL routes under an unprivileged Step 06
runtime role, verifies 004-before-003-before-005 ordering, empty-schema down/up,
populated-history rollback refusal, browser table/sequence denial, runtime history
deletion denial, foreign keys and one-to-one checkout constraints. Separate booking
and payment foreign keys rely on trusted backend code to pair the same booking's
payment. The backend creates and tests those pairs atomically. A compromised runtime
database role remains a release risk, consistent with Step 06's shared-role boundary.


### Independent pre-commit verification, 10 November 2026

A temporary detached checkout of 5e89381 plus exactly the 20 proposed payment files
passed 99 backend tests with zero failures and zero skips. This includes 33 isolated
checkout/adapter/application tests, 15 PostgreSQL payment tests and 14 unchanged
Step 06 PostgreSQL authorization tests. The remaining 37 backend regressions cover
existing customer, administrator and access behavior. These are subsets of 99.
Frontend: 14 passed, zero skipped. Lint and production build passed, including a
build with the development sandbox flag set which still excludes customer sandbox
controls. No environment files or certificates entered the temporary checkout.
Python and Node dependencies were reused without linking application source.

Corrections from review: grant the new checkout table to Step 06's unprivileged
runtime when 004 precedes 003, refuse populated checkout rollback, reject PostgreSQL
CLI host-query overrides, reject coerced safari IDs, align payment travel-date checks
with Nairobi, remove redundant privacy middleware, and correct fixture/setup docs.
Real application wiring verifies privacy headers, disabled payment gates, private
payment records, and continued ordinary booking/enquiry submissions. No payment
activation, real provider request, hosted migration, push or deployment occurred.
