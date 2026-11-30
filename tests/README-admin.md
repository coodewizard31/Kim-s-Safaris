# Local administrator verification

All verification below uses disposable SQLite records and test authentication.
No .env edit, hosted database connection, Supabase request or production data change
is needed. The normal `/admin` route and authentication module are unchanged.

## Automated checks

From `/Users/cate/Kim-s-Safaris/backend`:

```sh
.venv/bin/python -m unittest discover -s tests -v
```

From `/Users/cate/Kim-s-Safaris`:

```sh
node --test tests/admin-utils.test.mjs
npm run lint
npm run build
git diff --check
```

## One final local browser review

1. In terminal 1:

   ```sh
   cd /Users/cate/Kim-s-Safaris/backend
   .venv/bin/python tests/serve_admin_fixture.py
   ```

   Wait for Uvicorn on `http://127.0.0.1:8013`. This creates an in-memory database,
   runs the audit migration there and seeds three bookings and one vehicle enquiry.
   Restarting resets all records and audit history. Every identity check is mocked
   locally. The ordinary backend database dependency is overridden.

2. In terminal 2:

   ```sh
   cd /Users/cate/Kim-s-Safaris
   npm run dev -- --config tests/vite.admin-fixture.config.js
   ```

   Wait for Vite on `http://127.0.0.1:5178`. The explicit test configuration serves
   a test-only auth module and proxies API calls to port 8013. Do not use this
   configuration for deployment or with a real backend. No new package installation
   is required. The regular `npm run dev` still uses the original configuration.

3. Open `http://127.0.0.1:5178/admin` in a local browser. Sign in using
   `first-admin@example.test` with password `fixture-password`.
   Expect three total/pending bookings and one total/pending vehicle enquiry.
   Recent records should be newest first. All records are fixture data.

4. Open Safari Bookings. Search for `test@example.com`, `Test Customer`, the test
   phone `0712345678`, then `#1`. `#1` should select exactly record 1. Choose a status
   filter and verify the count and empty-filter message. Clear filters, open booking
   1 and change Pending to Confirmed. Review the proposed change, choose Keep current
   status and verify no change. Review again and Confirm change. Verify the success
   message and Pending → Confirmed history with administrator ID first-admin.
   Return to Pending, refresh and verify persistence and a second audit entry.

5. Open Vehicle Enquiries and view enquiry 1. Verify Toyota Noah, Nairobi CBD,
   Naivasha, four passengers, customer contact and Child seat requested. Pickup must
   display `01 Jan 2030, 10:30 EAT`, even if the computer uses a different timezone.
   Save Contacted, Completed, Cancelled and Pending in sequence. Verify each success
   message, history entry and saved status after Refresh records. Filter by Completed
   when the saved record is Pending and verify the empty-filter message.

6. Open Experiences & Pricing. Verify the existing draft form, details editor,
   price editor and Hide/Publish controls. Existing API tests also exercise draft
   creation, price validation, publication readiness and public visibility.

7. Sign out. Repeat with `second-admin@example.test`, same test password. Verify
   equal access and a status change attributed to second-admin. Sign out and try
   `outsider@example.test`, same test password. Administrator access must be denied.
   A page reload with an approved session should restore the dashboard.

8. Repeat the overview, tables and record details at a narrow mobile width.
   The page should fit the viewport. Tables scroll horizontally inside their own
   containers. Labels, status controls, notes and history should remain readable.

9. For connection errors, stop terminal 1 and click Refresh records or Refresh
   overview. Verify an error message. Restart terminal 1, refresh, and verify recovery.
   This restarts the fixture data. To check the empty database state, use the backend
   empty-list tests. Stop both servers with Ctrl+C when finished.

## Account configuration

Production access still uses the existing verified Supabase account IDs in
`ADMIN_USER_IDS`. Both Kim's and his wife's individual IDs must already be listed
there. No account configuration was read or changed during this implementation.
Tests verify equal access for two independently approved identities and denial for
an authenticated outsider. No second role tier or shared login was introduced.

## Verification boundary

Backend integration tests use real SQLAlchemy transactions and in-memory SQLite.
The local browser fixture uses the same API routes, request helper and React screens,
with mock authentication only. Real Supabase sign-in and production data were not
accessed. PostgreSQL migration security and row-lock behavior require isolated
PostgreSQL verification before release. See backend/migrations/README.md.

## Step 08 audit fixture

The fixture now includes the ordinary read-only payment-record routes and main-app
customer privacy middleware. Its payment table starts empty, so the Payments tab
shows “No payments yet” rather than a fixture-only 404. This does not enable payment
booking creation, checkout or provider calls. For a review without loading dotenv
settings, start it with:

```sh
PYTHON_DOTENV_DISABLED=1 PAYMENTS_ENABLED=false .venv/bin/python tests/serve_admin_fixture.py
```

Step 08 reran all 100 backend tests, including 29 opt-in checks against disposable
local PostgreSQL databases. These results do not verify hosted database settings.

For the local SQLite fixture, Uvicorn uses asyncio explicitly. Verify request
recovery by dropping the first successful response in the browser and submitting
again from the same review screen. Check for one record and the original reference.

## Repeatable release browser tests

`npm run test:e2e` starts its own disposable API and builds a mock-auth frontend.
The API uses a temporary file-backed SQLite database with separate pooled
connections, not one shared in-memory connection. Restarting clears its records.
Both payment flags are forced false, dotenv loading is disabled, and access logs
are disabled. Do not deploy the fixture or `dist-e2e`.

The suite covers lost responses, stable request references, changed-details
blocking after uncertain receipt, admin management/audit, unauthorised access,
mobile/desktop layouts, themes, fonts, images and HTTP routing. See
`docs/render-deployment.md` for commands, configuration and verification limits.
