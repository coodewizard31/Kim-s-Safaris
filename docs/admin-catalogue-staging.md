# Experiences & Pricing staging redesign

## Existing backend, preserved

The repository already supports administrator listing, hidden draft creation, detail editing, positive price updates and visibility changes through `/admin/safaris`. The public `/safaris/` route returns published records only. This redesign uses those routes without changing backend code or database schema.

## Interface

Published and hidden experiences appear in separate lists beside a selected editor. One public description, category, departure, duration and pricing basis use the current supported fields. Details and price save separately, matching the existing endpoints. Draft publication waits for saved complete details and a positive price. Hide remains available for published records.

The public-card preview reuses the customer card component and includes clearly labelled unsaved edits. Existing image selection follows the saved/name-based mapping. No upload or new inclusion/policy fields are implied. Prices remain API-managed, with no currency editing or invented prices.

Edits remain in memory when switching records. Explicit catalogue reload asks before discarding unsaved edits. Interrupted draft creation requires reload and inspection before another creation attempt because the existing creation endpoint has no idempotency key. No automatic write retry is introduced.

## Staging recovery

Supabase project `kxfzxxqpqvcyhtoqfiur` was INACTIVE. Restoring the existing staging project recovered database connectivity. Readiness and published experiences returned HTTP 200, anonymous administrator listing returned 401, and payment methods reported disabled after applying `PAYMENTS_ENABLED=false` and `PAYMENTS_SANDBOX_AUTHORIZED=false` to the staging API only. Credentials, database privileges and production were not changed.

## Checks and boundaries

Desktop/mobile browser tests use an isolated FastAPI/SQLite fixture and synthetic identities. They cover creation, hidden/public visibility, detail and price persistence, preview, second-admin access, failed reads and uncertain creation. Hosted verification is separate and must be recorded in the release handoff.

No optimistic concurrency/version field or complete catalogue activity history is added. Concurrent administrator writes still follow existing backend behavior. No fabricated last-editor timestamp, minimum-group field, inclusion field or stale-edit lock is displayed. These require a separately scoped backend change.
