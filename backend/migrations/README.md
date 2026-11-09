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
