# Local prelaunch security review

No hosted database, credentials, records, environment files or certificate were changed.
This review inspects code, not the current Supabase project configuration.

## Verified in code

- Admin routes use server-side `require_admin`, which asks Supabase Auth to validate
  the bearer and compares the returned ID against server-configured ADMIN_USER_IDS.
  User-editable metadata is not used for authorization. Existing denial tests cover
  anonymous, expired, non-admin and configured admin identities.
- Public customer routes create pending records only. No public listing route exists.
  Client-supplied status, payment amounts and other extra fields are rejected.
- Contact lengths, phone structure, future dates and whole-number party sizes are
  validated on the server. Vehicle pickup times become UTC from EAT.
- New main-app privacy middleware prevents caching customer/admin/payment responses
  and removes submitted values from validation error responses. Values are not logged
  by this code. Deployment proxy logs and error monitoring still require review.
- Browser payment checkout requires both a development build and explicit
  VITE_ENABLE_PAYMENT_SANDBOX=true. Production builds cannot expose this UI switch.
  Existing backend provider is fixed to the IntaSend sandbox and rejects live config.
  No provider routes, adapters or tests were changed in this phase.

## Reviewed permission change proposal, not executed

The application uses a server SQLAlchemy connection for business records. The browser
uses Supabase for authentication, not direct business-table CRUD. Therefore anon and
ordinary authenticated users should have no direct privileges on business tables.
RLS and grants are separate controls. See the official source:
https://supabase.com/docs/guides/api/securing-your-api

Before approval, obtain a schema/privilege backup and inspect pg_policies,
information_schema.role_table_grants, pg_roles, pg_auth_members and pg_default_acl.
Inspect public views, RPC functions (especially SECURITY DEFINER), exposed schemas,
sequences, storage buckets and API exposure settings. Do not assume absent policies.
Check the actual backend role has deliberate CRUD/sequence access and either owns
these tables or has an explicitly reviewed RLS policy. Do not grant browser roles
BYPASSRLS or broaden the service role to fix a denied backend connection.

For each existing business table below, the proposed transaction is:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '30s';
ALTER TABLE public.bookings ENABLE ROW LEVEL SECURITY;
REVOKE ALL PRIVILEGES ON TABLE public.bookings FROM PUBLIC, anon, authenticated;
-- Repeat these two statements for vehicle_enquiries, payments, safari_packages,
-- admin_status_audit and payment_checkouts when each exists in the approved schema.
-- For each table's actual serial/identity sequence, revoke ALL PRIVILEGES from
-- PUBLIC, anon, authenticated. Inspect pg_get_serial_sequence rather than guess.
COMMIT;
```

This is a review template, not an executable migration. No policy is deleted, no
business row is altered and no new broad grant is proposed. Existing inherited role
memberships, views and privileged functions could still expose records, so test
those paths explicitly. Review owner-specific default privileges to prevent newly
created business tables/sequences from regaining public access. Keep Auth schemas
and Supabase-managed objects out of this change.

Release preparation: turn the approved table/sequence inventory into a versioned
migration, validate on an isolated PostgreSQL copy with representative roles, then
obtain explicit production authorization. Test anon and authenticated SELECT,
INSERT, UPDATE and DELETE denial, hidden safari denial, and normal backend public
listing, request creation and admin management. Validate admin audit writes and the
sandbox suite. Compare row counts and existing values before/after. Preserve a
snapshot of grants/RLS settings for rollback. Do not blindly disable RLS as rollback.
No permission proposal is ready for production until these checks pass.

## Outstanding launch checks

Actual hosted grants, RLS, role membership, exposed views/RPCs and TLS verification
are unknown. No connection was made to inspect them. Review database.py deployment
connection settings with the owner without printing credentials or changing the
certificate. Pin reviewed dependency versions and assess registry advisories before
release. Require strong admin passwords and MFA, account-removal/session procedures,
HTTPS, restricted deployment origins, log redaction and a retention/deletion policy.
Public request endpoints need deployment-level abuse controls and request-size
limits. Migration 006 supports server-side replay protection for requests with a
key. The mounted forms reuse the key when retrying the same details. A reload or
changed details require checking with Kim before retrying an uncertain request.
The public forms do not store customer data in browser storage.

## Follow-up verification

Local PostgreSQL authorization checks exercise the dedicated runtime role and
direct browser-role denial. The hosted review and release checklist lives in
[prelaunch-acceptance.md](prelaunch-acceptance.md). Keep provider settings disabled
for the request-only release.
