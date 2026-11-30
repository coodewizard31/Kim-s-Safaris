# Step 06: database authorization

Prepared for local source-control review and tested on PostgreSQL 18.6.
No hosted connection or deployment. No application code, authentication configuration, payment code,
environment file or certificate changed. These are manual migrations, matching the
existing repository convention. Nothing runs on application startup.

## Files and scope

- `004_database_authorization.py`: transactional upgrade and generated rollback SQL.
- `004_authorization_inventory.sql`: read-only review inventory.
- `../tests/test_database_authorization.py`: disposable local PostgreSQL verification.

The required inventory is public.safari_packages, bookings, vehicle_enquiries,
admin_status_audit and payments. payment_checkouts is hardened only if present. This
protects the existing payment tables without applying migration 003 or activating a
provider. Other schemas, tables, grants and Supabase-managed objects are untouched.

The migration enables RLS, revokes all table/owned-sequence privileges from PUBLIC
and explicitly supplied browser roles, and replaces the supplied backend role's
privileges on these objects. Runtime privileges are SELECT/INSERT/UPDATE, except
admin_status_audit receives SELECT/INSERT only. Sequence access is USAGE only.
DELETE, TRUNCATE, REFERENCES, TRIGGER, ownership and grant options are not granted.
One backend-only policy per table permits trusted server operations. No direct
browser policy exists, including for published safari listings. Public listings
continue through the server's filtered API. Customer records have no user-owner
relationship, so an auth.uid() ownership policy would invent an unsupported model.

Supply an existing, separate backend runtime role after review. The script neither
creates production roles nor changes the connection string. The role must not own
the tables or possess superuser, BYPASSRLS, CREATEROLE, CREATEDB or replication powers.
No memberships are accepted for browser/runtime roles, including NOINHERIT paths.
Effective schema CREATE must already be absent and backend schema USAGE present.
Changing schema-wide grants is outside this table-scoped migration.

Existing policies, column ACLs, partition/inheritance, shared default sequences,
missing required tables, privileged browser roles and unexpected original ACL
grantors abort the transaction. Review and adapt against the actual inventory rather
than weakening these guards. Existing policies are never silently removed.
RLS FORCE state is preserved. A separate table owner remains privileged for schema
management. Other privileged roles, including a potential service_role, are not
assumed or altered. This is not a claim of safety against a compromised owner.

## Exact safe local verification

From `/Users/cate/Kim-s-Safaris/backend`:

```sh
KIMS_LOCAL_PG_URL=postgresql+psycopg://cate@127.0.0.1/postgres .venv/bin/python -m unittest discover -s tests -v
```

Use an explicitly approved LOCAL PostgreSQL cluster whose administrative user can
create/drop databases and roles. The tests create a UUID-named database and three
NOLOGIN roles, seed synthetic data, execute real PostgreSQL RLS/ACL operations and
exercise actual API routes under SET ROLE. Cleanup drops only those generated
objects. The account `cate` above is the local account tested here, not a required
production name. No .env DATABASE_URL is used. Without KIMS_LOCAL_PG_URL the new
PostgreSQL tests skip, so a green run with skips is insufficient for release.

The CLI accepts numeric loopback PostgreSQL URLs only and rejects query options,
DNS names and socket URLs. It does not load .env. Validate a prepared local copy:

```sh
.venv/bin/python migrations/004_database_authorization.py --database-url postgresql+psycopg://LOCAL_OWNER@127.0.0.1/LOCAL_COPY --backend-role REVIEWED_RUNTIME_ROLE --browser-role REVIEWED_ANON_ROLE --browser-role REVIEWED_AUTHENTICATED_ROLE --rollback-file /private/tmp/kims-step06-review.rollback.sql
```

Replace uppercase identifiers with actual LOCAL inventory values. Default behavior
performs the migration, emits rollback SQL and rolls back the transaction. A unique
rollback filename is required. Add --apply-local only to persist on the disposable
copy. The CLI deliberately has no hosted bypass option. A local port must connect
to a local server, not an SSH tunnel. Retain the generated rollback and database
backup outside version control. Review rollback SQL before execution.

## Production preparation, review required before any execution

1. Obtain separate explicit authorization and a maintenance plan. Inspect the
   actual project and migration history through an approved release process. Do
   not change application .env, certificates or roles as part of this local work.
2. Obtain a recoverable schema/data backup and a role/global-object backup through
   the owner's approved tooling. Store securely. Record row counts and canonical
   customer-data hashes, schema owners, ACLs/grantors, column ACLs, sequence
   ownership/default dependencies, policies, RLS/FORCE flags and role memberships.
   Run the read-only inventory file only against an explicitly approved target.
3. Review exposed schemas/API settings, views and materialized views, all RPCs and
   SECURITY DEFINER routines, function search_path and EXECUTE grants, triggers,
   foreign tables and storage exposure. Inventory queries list public routines and
   views, but do not prove their bodies safe or cover other exposed schemas.
   Owner views and definer functions can expose data despite table revocations.
   Revoke inappropriate access or redesign those paths in a separate reviewed
   migration. This release is blocked until those paths are assessed.
4. Identify actual browser roles and connection/pooler role behavior. Provision a
   dedicated LOGIN runtime role via the owner's credential process if necessary.
   It needs NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION, no role
   memberships, no object ownership, schema USAGE and no schema CREATE. Verify
   permissions beyond this inventory too. Do not broaden service_role or add
   BYPASSRLS to bypass failures. Switching deployment credentials is a separate
   coordinated release. Leaving an owner connection in use defeats runtime least
   privilege even after browser grants are revoked.
5. Review creator-specific default ACLs. This migration does not alter defaults:
   they apply to every future object in a schema and need an independent owner
   inventory. For each reviewed creator, revoke unwanted table/sequence defaults
   from PUBLIC and actual browser roles at both global and public-schema levels.
   Schema-scoped revocation does not undo global defaults. For RPC creation,
   review global default function EXECUTE to PUBLIC as well. Capture exact prior
   defaults and author a reviewed inverse. Avoid changing Supabase-managed creators
   or Auth schemas. New business tables must receive RLS and explicit backend
   grants in their own migration. Future migration CI must enforce this contract.
6. Rehearse on an isolated local schema copy. Existing policies/grants may cause
   deliberate refusal. Adapt only after review, then rerun negative and regression
   tests. Test actual backend connection login/pooler behavior, not only SET ROLE.
   Rehearse rollback/reapply and compare data hashes and effective ACLs.
7. An approved release runner may call upgrade(connection, backend_role,
   browser_roles) in an explicit transaction. Capture and securely persist returned
   rollback SQL before commit. Do not remove the CLI's loopback guard. Bound lock
   and statement timeouts are included. Any error must roll back the entire
   transaction. Apply to the reviewed schema before switching the backend to its
   restricted role, with a maintenance window for transition and verification.
8. Verify effective denial of SELECT/INSERT/UPDATE/DELETE/TRUNCATE, column access,
   nextval/setval and role escalation for every exposed untrusted identity. Verify
   browser REST/RPC/GraphQL paths as well as SQL. Check public published-only safari
   listing, pending booking/enquiry creation, admin-only listings and status/audit
   writes, both configured admin IDs and denial of anonymous, invalid-token and
   ordinary authenticated accounts. Inspect errors without recording customer PII.
   Compare customer row counts/hashes and confirm unchanged data.

## Rollback

Before commit, use ROLLBACK. After commit, stop application writes, review current
schema/ACL drift and use the generated rollback SQL as the same reviewed owner.
The generated script is atomic and restores effective affected-role table/sequence
ACLs with grant options, initial RLS/FORCE state and removes only step06_backend
policies. It does not delete customer rows, drop tables or disable all RLS blindly.
It restores effective grants, not the distinction between NULL/default and explicit
ACL catalog representation. It refuses original affected grants from other grantors
rather than promising an inaccurate grantor restore. Unaffected-role ACLs remain.

Rollback restores previously unsafe browser grants when those existed. Treat this
as an exposure risk, restrict API access during rollback and prefer a targeted
forward fix when appropriate. Reject stale rollback if later policies/ACLs changed.
Coordinate runtime credential rollback separately. Full backup recovery is the
fallback for unexpected drift, never a reason to delete customer records.

## Validation and remaining boundaries

Independent verification uses committed HEAD plus only these four Step 06 files.
51 backend tests passed with no skips: 36 committed regressions, 14 opt-in real
PostgreSQL tests and one URL guard test. The same seven PostgreSQL checks run with
and without the optional payment_checkouts table. A synthetic table with a serial
key and seeded payload exercises optional-table ACLs, RLS and rollback without
importing the unfinished Step 04 model. Payment checkout/provider behavior belongs
to the separate, unchanged Step 04 tests and is not part of this security fixture.
14 frontend regression tests also passed in the isolated source copy.
The mixed working tree separately passed 65 backend tests, including existing
Step 04 payment regressions. This does not authorize payment activation.

New tests cover five required tables plus the optional table and their sequences, denied CRUD
and TRUNCATE, backend limits, RLS after accidental browser SELECT, successful real
customer/admin operations with audit, anonymous admin denial, hidden booking denial,
rollback/reapply and customer row preservation. Preflight rejection tests cover
memberships, column grants, schema CREATE, BYPASSRLS, runtime ownership and missing
tables. Existing tests validate invalid/non-admin identities and both approved admins
with mocked Auth responses. No hosted Auth request or payment-provider call is made.

The real PostgreSQL API test intentionally substitutes a synthetic approved admin.
It does not prove real token/session revocation behavior. Existing legacy regressions
use SQLite and mocked providers, not a second full PostgreSQL payment suite. Provider
compatibility and concurrent writes remain outside this increment. Current server
admin authorization uses Auth user validation and a server allowlist, not editable
metadata. No change to that model is needed for this scope.

The shared backend role has table-wide access because public submissions and admin
operations use the same trusted API process. RLS does not distinguish those routes.
A compromised backend remains a customer-data risk. No database migration alone
fixes abuse of public endpoints, retention, log/proxy leakage or admin session policy.

Separate payment findings remain open: boolean guest counts, non-ASCII webhook
challenge errors, exposed backend endpoints despite hidden UI, missing server
idempotency and abuse controls. Provider selection stays on hold. These tests do not
approve payment activation.

References: PostgreSQL RLS rules and ownership/bypass semantics:
https://www.postgresql.org/docs/current/ddl-rowsecurity.html
Supabase grants, RLS, defaults and exposed-object guidance:
https://supabase.com/docs/guides/api/securing-your-api
