# Step 02: nullable draft prices

Status: prepared, not applied to a hosted database. These are manual PostgreSQL scripts,
not Supabase CLI migration history. The repository had no migration framework.

## Scope

001_nullable_draft_price.up.sql changes only public.safari_packages.price nullability.
Existing records, prices, defaults and permissions are preserved. The operation runs in
one transaction with bounded lock and statement timeouts. A timeout aborts the transaction.
No script runs automatically on application startup.

001_nullable_draft_price.down.sql restores NOT NULL only if no unpriced drafts exist.
PostgreSQL rejects the rollback otherwise. Do not delete drafts or fill invented prices
in order to force rollback. Complete draft pricing or leave the nullable schema in place.

## Release sequence

1. Review the target schema, migration history and backup before scheduling a change.
2. Test the up script against an isolated PostgreSQL copy of the existing table.
   Confirm an existing priced record is unchanged and a hidden NULL-price draft inserts.
3. Verify rollback fails without data loss while that draft exists. Add a genuine price,
   then verify rollback succeeds. Reapply the up script and run the backend suite.
4. Obtain explicit approval before applying any script to the live Supabase database.
5. Apply the nullable-price migration before enabling draft creation in the application.
   A Python model change or create_all does not migrate an existing table.
6. Verify creation, detail edits, price updates, publication and public visibility.

## Verification completed locally

Backend tests use isolated in-memory SQLite, real SQLAlchemy persistence and ASGI requests.
They cover creation, both configured admin identities, denied access, validation,
rollback, hidden public visibility and publication readiness. Existing payment tests pass.
Frontend lint and production build pass. PostgreSQL migration execution remains unverified:
a disposable local PostgreSQL server failed during initdb because shared memory access
was denied by the execution environment. No hosted connection was attempted.

## Deferred requirements

Broader database security remediation remains a prelaunch blocker. Activity logs,
concurrent-edit protection and server-side request idempotency are outside this increment.
The form disables repeat submissions while a request is pending. After a connection
failure, check the saved list before retrying because the server could have committed.

# Step 03: administrator status audit

`002_admin_status_audit.py` adds only the `admin_status_audit` table and its
record-history index. No changes to existing booking, enquiry, safari or payment
columns are required. The migration contains its own frozen schema definition,
independent of future application model changes. No new dependencies are required.

Status changes and audit inserts share a single transaction. PostgreSQL row locks
serialize changes to the same record, preserving the previous status in the audit.
Repeated saves of the current status create no audit entries. History starts with
changes made after this feature is enabled. Prior changes are not reconstructed.

The PostgreSQL upgrade enables RLS without public policies and revokes table and
sequence privileges from PUBLIC and, when present, anon/authenticated. The existing
backend database role must own the table or have appropriate private privileges and
RLS access. Browser clients never read audit data directly through Supabase.

Local CLI verification, from backend, with a fresh disposable database filename:

```sh
.venv/bin/python migrations/002_admin_status_audit.py up --database-url sqlite:////private/tmp/kims-admin-migration-check.sqlite
.venv/bin/python migrations/002_admin_status_audit.py down --database-url sqlite:////private/tmp/kims-admin-migration-check.sqlite --allow-audit-history-deletion
.venv/bin/python migrations/002_admin_status_audit.py up --database-url sqlite:////private/tmp/kims-admin-migration-check.sqlite
```

Use a fresh filename for a new run. The migration deliberately fails if the table
already exists. Do not run the CLI against the application database for testing.
The CLI permits only SQLite and loopback PostgreSQL. A reviewed release process
would call `upgrade(connection)` inside `engine.begin()` for the approved target.
Do not use `create_tables.py` as a substitute for this migration's security setup.

Rollback drops only the audit table, permanently removing its history. Existing
booking/enquiry statuses and customer records stay unchanged. Preserve an audit
backup before a real rollback. Roll back the application status-management changes
with the migration, because the new status routes require the audit table.

Verification: automated tests run the actual upgrade, write audits through the API,
roll back, verify business records survive, reapply, and write audits again. The CLI
up/down/up sequence also passed on isolated SQLite. Local PostgreSQL initialization
failed with a shared-memory permission error, so PostgreSQL DDL, RLS permissions and
row locking still require execution against an isolated PostgreSQL instance before
release. No hosted database connection or live migration was attempted.

Apply the audit migration before enabling this dashboard's status editing against
an existing database. Do not apply to live Supabase without a separate approved
release. See `tests/README-admin.md` at the repository root for safe browser review.
