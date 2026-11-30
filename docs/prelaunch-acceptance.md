# Kim’s Safaris prelaunch checklist

## Configure a request-only staging site

- [ ] Confirm the hosting platform, final domain, DNS owner and TLS certificate.
  Use the candidate [nginx config](nginx-site.conf.example) or implement the same
  routing rules on the chosen host. Serve the built frontend, proxy same-origin
  /api requests to the private FastAPI server with the prefix stripped, and keep
  asset/API 404s separate from the known app routes. Validate backend redirects
  preserve the public scheme, host and /api prefix, including trailing slashes.
- [ ] Fill the two .env.example templates through build-time public settings and
  the backend secret store. Set both payment flags false. Only the Supabase URL
  and publishable key belong in the browser. Verify /api/health and disabled
  /api/payments/methods. Do not publish .env files, private keys or certificates
  from the repository working directory. Bind the backend privately.
- [ ] Verify HTTPS, direct links and reloads on /transport, /contact and /admin.
  Verify missing assets and unknown URLs return 404, /admin sends noindex,
  sensitive API responses send no-store, and throttling, body limits and
  timeouts work with the trusted proxy chain. Check edge logs, monitoring and
  request traces for accidental customer details, auth headers and request keys.
- [ ] Keep staging access restricted and out of indexes. After the final origin
  and public content are approved, generate canonical URLs, social previews and
  a sitemap for /, /transport and /contact. Check them from the hosted build.

## Review hosted database access before any release

- [ ] With an authorized operator, run a read-only inventory using
  backend/migrations/004_authorization_inventory.sql as the starting point.
  Include schemas exposed through the Data API, table and column grants,
  inherited memberships, sequences, default privileges, RLS policies, views,
  RPCs (especially SECURITY DEFINER) and any storage or API consumers. Add
  payment_rate_limits to the review if present. Compare with migration 004 and
  account for the dedicated grants applied by 003 and 005.
- [ ] Record which role owns tables and which role FastAPI uses. Require TLS
  identity verification for the actual database endpoint. Verify direct or
  pooled connection compatibility. A dedicated runtime role needs the reviewed
  business-table, sequence and policy access. Review query and connection logs
  without exporting secrets or customer data.
- [ ] On an isolated staging copy, test public and ordinary signed-in identities
  against the Data API and privileged views/RPCs. Expected result is no direct
  access to private records. Test the runtime role through browsing, booking,
  enquiries and admin status/audit. Confirm both intended admin identities are
  allowlisted by ID, ordinary and expired sessions receive denial, and removal
  from the allowlist removes access. Recheck MFA and account recovery ownership.

## Rehearse migration and recovery

- [ ] Capture the deployed build revision, schema history, grants/RLS inventory,
  expected row counts, and verified pre-change backup or restore point. Record
  operator, retention, time to restore and acceptable data loss. Prove recovery
  by restoring to an isolated target and checking sample records and grants.
- [ ] Reconcile actual schema and dependencies before applying migrations.
  Review the documented dependency order for 001–005, including 004 before
  003/005 in the tested checkout setup. Apply pending migrations to an isolated
  copy first. Apply 006 before the new API because it reads and writes the new
  nullable request columns. It adds unique keys to the existing tables and
  does not backfill customer rows. Rehearse lock timeouts on realistic data.
- [ ] On API failure, roll the application back to the previous verified build
  while retaining the additive 006 columns and saved requests. A frontend or
  backend that predates replay protection does not offer the new recovery
  guarantee. Prefer a forward fix after keyed requests exist. The 006 down
  migration deliberately refuses to remove keys once they exist. Follow each
  earlier migration’s own rollback constraints and preserve audit history.
- [ ] Verify the restored or rolled-back service before reopening submissions.
  Reconcile requests created during any recovery window using references and
  the saved admin records.

## Accept the customer and admin journeys on staging

- [ ] On desktop and mobile, verify site navigation, both themes, keyboard
  focus, form labels and status announcements, image loading and no page
  overflow. Record a cold-cache mobile run and review real LCP and CLS.
- [ ] Use fictional data for a booking and an enquiry. Confirm customer
  references, correct Kenya dates, unchanged data on retry, successful admin
  review, status change and audit history. Drop one response after the server
  saves, then retry with the same mounted form. One row and the original
  reference must result. After reloading or editing an uncertain submission,
  check with Kim through the contact page before sending another request.
- [ ] Approve the actual public experiences, prices, pricing units and
  inclusions, transport details, quote and booking follow-up owner, response
  expectations, and customer-data retention and deletion. Remove the
  development preview label only after the published data is approved.
- [ ] Keep payments disabled. Collect Kim’s separate decision on merchant
  ownership and provider, deposit or full-payment terms, cancellation/refund
  terms, and receipts/reconciliation before any payment acceptance work.
