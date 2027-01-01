# Connected staging admin workspace

## Scope and rollout boundary

Customers, Analytics, Partners, Assignments, Settings and the combined activity feed use authenticated FastAPI endpoints. The rollout is enabled only on staging API service `srv-dc6megu8bjmc738fnfh0`. Local fixtures use an explicit test-only environment flag. No production service or payment flag is changed.

Customers and Analytics read existing records. Migration 008 adds four private tables: `admin_partners`, `admin_assignments`, `admin_workspace_settings`, `admin_workspace_audit`. It does not alter existing business tables or their grants. The initial settings row has blank contact overrides and in-app alerts disabled. No prices, suppliers, customer identities or policies are seeded.

## Operator workflow

1. Open Partner Assignments, then Partners. Add a name, driver/guide/supplier role, phone and optional email. Partners can be edited or deactivated. Existing assignments must be released before deactivation. Partners with assignment history retain their service role.
2. Confirm a booking or transfer through its status controls. Transfers now have an explicit Confirmed status, separate from Contacted.
3. Open Assignments. Select a confirmed request, choose a service role and active partner, review, then confirm. Same-day assignments produce a conflict unless the administrator explicitly acknowledges availability. The system does not infer timeslot availability or introduce a one-job-per-day business policy.
4. Release an assignment to preserve its history. Moving a request out of Confirmed automatically releases active assignments in the same audited transaction.
5. Customers groups request contacts by matching normalized name, email and phone. It does not create or merge verified customer accounts. Profiles show up to 50 bookings, 50 transfers and 100 linked payment records, with total request counts.
6. Analytics uses an inclusive date range of up to 366 days in Africa/Nairobi. Counts use request receipt dates, including cancelled requests in their own status counts. All staging payments are excluded from business-revenue reporting. Provider labels alone do not establish real revenue. Saved payment status remains available through Payments and linked customer history.
7. Settings saves business contact overrides and in-app pending-enquiry alerts. Empty contact overrides preserve existing questionnaire contacts. Public `/site/contact` returns only email and phone, through FastAPI. Email, SMS and WhatsApp notifications remain off. Account permissions, privacy-policy editing, retention/deletion and payment activation are not editable.
8. Settings activity combines existing request status audits with append-only partner, assignment and settings events. Events record the verified administrator ID and server time. Contact values are omitted from workspace audit details.

## Security and concurrency

All private routes retain server-verified administrator authentication. Both configured administrators have equal access. Version checks reject stale partner, assignment and settings writes. Parent-request and partner row locks serialize assignment decisions. Unique request/service-role keys prevent duplicate active slots. Partner creation uses a client UUID to make retrying the same creation request idempotent.

New tables have RLS, separate `kims_owner` ownership and explicit column-limited `kims_runtime` grants. PUBLIC, anon, authenticated and service_role receive no table/sequence access. Runtime cannot delete records, edit audit entries, change primary keys or insert additional settings rows. There are no new SECURITY DEFINER functions or direct browser database reads.

Supabase guidance: https://supabase.com/docs/guides/api/securing-your-api

## Deployment order

1. Verify staging project `kxfzxxqpqvcyhtoqfiur`, runtime identity and existing table permissions. Save a metadata fingerprint. Do not target production.
2. Run backend integration tests, frontend/browser tests and `tests/rehearse_workspace_postgres.py` on disposable local PostgreSQL. The rehearsal covers restrictive grants, actual runtime API queries, competing settings writes and guarded up/down/up rollback.
3. Apply `migrations/008_admin_workspace.up.sql` using an approved staging owner/migration connection in one transaction. No application startup migration occurs.
4. Verify new ownership, RLS, runtime privileges, absent API-role privileges and unchanged existing schema/grants.
5. Push the reviewed staging branch. Deploy the staging API first. `/ready` checks the new tables when the staging workspace is enabled. Confirm payment methods remain disabled.
6. Deploy the staging website. Saved records become the default; labelled sample previews stay separate.
7. Complete signed-in hosted checks using synthetic records and both staging administrators. Confirm partner/settings persistence, conflict rejection, contact override and actor history. Restore contact overrides and alert preferences after synthetic checks.

## Rollback

Prefer application rollback or a forward fix while preserving all four additive tables. The SQL down migration refuses when partners, assignments, audit events or modified settings exist. Do not erase records to force rollback. Keep a compatible frontend/backend Confirmed transfer status when rolling back after confirmed transfers exist. Do not rewrite customer request statuses to force an older UI to accept them.

The local migration rehearsal intentionally clears only its disposable database to test empty down/up. It never clears hosted staging records.

## Staging migration verification

Migration history version `20270101141227`, name `admin_workspace_008`, was applied only to staging. The first attempt refused the migration connection’s missing inherited REFERENCES access and rolled back completely. The final migration explicitly switches to the existing owner role and resets the role at the end. No grants or role memberships were broadened.

All four private tables have the expected owner, RLS and no API-role column grants. Runtime SELECT and append-audit privileges are present. Explicit audit IDs/timestamps and audit UPDATE/DELETE are denied. Initial contact overrides remain empty and alerts are disabled.

The existing-schema/column-grant fingerprint matches after accounting for PostgreSQL’s expected internal foreign-key trigger flag on vehicle_enquiries. New assignment foreign keys add internal referential-integrity triggers to the referenced booking/enquiry tables. Existing columns, ownership, RLS policies, indexes and column grants remain unchanged.
